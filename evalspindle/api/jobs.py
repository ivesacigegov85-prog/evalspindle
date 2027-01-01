"""Single-host execution coordinator with bounded concurrency and cooperative pause."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from ..core.models import Plan
from ..core.pricing import PRICES
from ..core.safety import PolicyViolation, Redactor
from ..runners.engine import Engine
from ..storage.database import RunConflict, Store


class Jobs:
    def __init__(self, store: Store, allow_models: bool):
        self.store = store
        self.engine = Engine(store)
        self.allow_models = allow_models
        self.pool = ThreadPoolExecutor(1, thread_name_prefix="evalspindle")
        self.lock = threading.Lock()
        self.active: dict[str, threading.Event] = {}
        self.failures: dict[str, str] = {}

    def close(self) -> None:
        with self.lock:
            for stop in self.active.values():
                stop.set()
        self.pool.shutdown(wait=True)

    def preview(self, plan: Plan) -> dict:
        if plan.total > 2000 or plan.concurrency > 16:
            raise ValueError("Studio limit is 2,000 trials at concurrency 16")
        if Redactor().clean(plan.model_dump(mode="json")) != plan.model_dump(mode="json"):
            raise PolicyViolation("Remove credentials or private fields before saving or running")
        for agent in [*plan.agents, plan.judge]:
            if not agent:
                continue
            if (
                agent.key_env
                or agent.command
                or agent.price
                or agent.target
                or agent.endpoint
                or (
                    agent.adapter != "demo"
                    and (
                        not self.allow_models
                        or (
                            agent.adapter != "ollama" and (agent.adapter, agent.model) not in PRICES
                        )
                    )
                )
            ):
                raise PolicyViolation(
                    "Use a local profile or an explicitly enabled preset. Trusted integrations run from the CLI"
                )
        if (any(a.network for a in plan.agents) or plan.judge) and (
            plan.run_usd > 1 or plan.daily_usd > 2
        ):
            raise PolicyViolation("Studio allows at most 1 USD per run and 2 USD per UTC day")
        return self.engine.quote(plan)

    def submit(self, plan: Plan, approval: str | None, resume: str | None = None) -> str:
        quote = self.preview(plan)
        if quote["requires_approval"] and quote["approval"] != approval:
            raise PolicyViolation("Review and approve this plan's price quote")
        uid = resume or uuid4().hex
        if resume:
            row = self.store.get(uid)
            if row["status"] != "paused" or quote["signature"] != row["signature"]:
                raise RunConflict("Only paused runs with identical plans may resume")
        with self.lock:
            if self.active:
                raise RunConflict("Wait for the current Studio run to finish or pause it")
            stop = threading.Event()
            self.active[uid] = stop
            self.failures.pop(uid, None)
            self.pool.submit(self._execute, uid, plan, approval, resume, stop)
        return uid

    def _execute(
        self, uid: str, plan: Plan, approval: str | None, resume: str | None, stop: threading.Event
    ) -> None:
        try:
            self.engine.run(plan, run_id=uid, resume=resume, approval=approval, stop=stop)
        except Exception as exc:
            with self.lock:
                if len(self.failures) > 100:
                    self.failures.pop(next(iter(self.failures)))
                self.failures[uid] = type(exc).__name__
        finally:
            with self.lock:
                del self.active[uid]

    def status(self, uid: str) -> dict:
        with self.lock:
            if uid in self.failures:
                return {
                    "id": uid,
                    "status": "error",
                    "error": self.failures[uid],
                    "completed": 0,
                    "total": 0,
                }
            if uid in self.active:
                try:
                    row = self.store.progress(uid)
                    # A newly queued resume may still see the previous paused row.
                    # Publish a terminal state only after this worker has released its slot.
                    row["status"] = "running"
                except KeyError:
                    return {"id": uid, "status": "queued", "completed": 0, "total": 0}
            else:
                row = self.store.progress(uid)
        return {k: row[k] for k in ("id", "status", "completed", "total", "error")}

    def pause(self, uid: str) -> None:
        with self.lock:
            if uid not in self.active:
                raise RunConflict("No active job with this ID")
            self.active[uid].set()
