"""Public orchestrator. No FastAPI, browser, provider SDK or thread pool required."""

from __future__ import annotations

import asyncio
import contextlib
import platform
import re
import threading
from collections.abc import Callable
from dataclasses import dataclass
from importlib import metadata
from uuid import uuid4

from .. import __version__
from ..adapters.registry import Registry
from ..core.models import TURN_PROTOCOL, Plan, Result, digest
from ..core.pricing import quote
from ..core.report import Report, compare_reports, summarize_final
from ..core.safety import PolicyViolation, Redactor
from ..storage.database import Store
from .trial import Trial


@dataclass(frozen=True)
class Progress:
    run_id: str
    completed: int
    total: int
    result: Result


def environment() -> dict:
    versions = {}
    for pkg in (
        "pydantic",
        "SQLAlchemy",
        "httpx",
        "PyYAML",
        "jsonschema",
        "openai-agents",
        "openai",
    ):
        with contextlib.suppress(metadata.PackageNotFoundError):
            versions[pkg] = metadata.version(pkg)
    return {
        "engine": __version__,
        "turn_protocol": TURN_PROTOCOL,
        "python": platform.python_version(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "dependencies": versions,
        "timezone": "UTC",
    }


class Engine:
    def __init__(self, store: Store | None = None, registry: Registry | None = None):
        self.store = store or Store()
        self.registry = registry or Registry()

    def quote(self, plan: Plan) -> dict:
        specs = [a for a in [*plan.agents, plan.judge] if a]
        redact = Redactor(a.key_env for a in specs if a.key_env)
        identifiers = [
            [
                a.name,
                a.model,
                a.adapter,
                a.revision,
                a.prompt_version,
                a.key_env,
                a.endpoint,
                a.price.source if a.price else None,
            ]
            for a in specs
        ]
        identifiers.extend([[t.id, t.version, t.category] for t in plan.suite.tasks])
        if redact.clean(identifiers) != identifiers:
            raise PolicyViolation("Sensitive text in public identifiers or pricing metadata")
        self.registry.validate(plan)
        return quote(plan, self.registry.versions)

    def manifest(self, plan: Plan, preview: dict, redactor: Redactor) -> dict:
        config = plan.model_dump(mode="json")
        for a in [*config["agents"], config["judge"]]:
            if a:
                if a["command"]:
                    a["command_hash"] = digest(a["command"])
                    a["command"] = ["<local argv omitted>"]
                a["prompt_hash"] = digest(a["prompt"])
        return redactor.clean(
            {
                "environment": environment(),
                "plan": config,
                "task_hashes": {t.id: t.fingerprint for t in plan.suite.tasks},
                "plugins": self.registry.versions,
                "pricing": {k: v for k, v in preview.items() if k != "approval"},
                "limitations": [
                    "Only observed calls and synthetic state are evaluated. External side effects of trusted code may be invisible.",
                    "Local demo profiles are deterministic reference programs. They do not represent hosted model quality.",
                    "Null means unavailable. Cost is an API text estimate, excluding infrastructure and account adjustments.",
                    "Judge verdicts are subjective and separate from objective pass/fail. Replay does not execute tools.",
                    "Timing includes setup, evaluation, optional judge and retries. Repeated outcomes may differ across providers.",
                ],
            }
        )

    async def run_async(
        self,
        plan: Plan,
        *,
        approval: str | None = None,
        resume: str | None = None,
        run_id: str | None = None,
        baseline: Report | None = None,
        baseline_agent: str | None = None,
        progress: Callable[[Progress], None] | None = None,
        stop: threading.Event | asyncio.Event | None = None,
    ) -> Report:
        # Snapshot mutable SDK data before any work. A quote is valid for one configuration.
        plan = Plan.model_validate(plan.model_dump(mode="json"))
        paired: dict[str, str] = {}
        if baseline is not None:
            baseline = baseline.model_copy(deep=True)
            baseline.require_complete()
            names = {r.agent for r in baseline.results}
            for spec in plan.agents:
                base = baseline_agent or (
                    spec.name if spec.name in names or len(names) != 1 else next(iter(names))
                )
                if base not in names:
                    raise ValueError("Choose a matching baseline agent before running")
                paired[spec.name] = base
        elif baseline_agent:
            raise ValueError("Provide a baseline with the selected baseline agent")
        preview = self.quote(plan)
        if preview["requires_approval"] and approval != preview["approval"]:
            raise PolicyViolation(
                "Review Engine.quote(plan) and explicitly approve this exact plan before any network call"
            )
        specs = [*plan.agents, plan.judge]
        redact = Redactor(a.key_env for a in specs if a and a.key_env)
        manifest = self.manifest(plan, preview, redact)
        if baseline is not None:
            manifest["baseline"] = redact.clean(
                {"id": baseline.id, "report_hash": digest(baseline), "pairs": paired}
            )
        uid = resume or run_id or uuid4().hex
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", uid):
            raise ValueError("Invalid run ID")
        if resume and self.store.exposure(run_id=uid)["held"]:
            raise PolicyViolation(
                "An unresolved hold prevents redispatch. Reconcile with the provider before starting a new run"
            )
        label = redact.text(plan.label or plan.suite.name)
        owner = self.store.begin(
            uid, label, preview["signature"], manifest, plan.total, resume=bool(resume)
        )
        completed = self.store.done(uid)
        count = len(completed)
        jobs = enumerate(
            (a, t, i)
            for a in plan.agents
            for t in plan.suite.tasks
            for i in range(1, plan.repeats + 1)
        )

        async def worker() -> None:
            nonlocal count
            for index, (a, t, i) in jobs:
                if stop and stop.is_set():
                    return
                job = Trial(self.store, self.registry, redact, plan, uid, owner, a, t, i)
                if job.cell in completed:
                    continue
                if (
                    resume
                    and (a.network or plan.judge)
                    and self.store.exposure(run_id=uid, cell=job.cell)["settled"]
                ):
                    raise PolicyViolation(
                        "A partial remote trial has settled charges. Automatic redispatch denied"
                    )
                result = await job.run()
                self.store.save(uid, owner, job.cell, index, result)
                count += 1
                if progress:
                    progress(Progress(uid, count, plan.total, result))
                await asyncio.sleep(0)

        async def heartbeat() -> None:
            while True:
                await asyncio.sleep(12)
                self.store.heartbeat(uid, owner)

        pulse = asyncio.create_task(heartbeat())
        try:
            async with asyncio.TaskGroup() as pool:
                for _ in range(min(plan.concurrency, plan.total - count)):
                    pool.create_task(worker())
            status = "completed" if count == plan.total else "paused"
            report = Report.read(self.store, uid)
            saved_manifest = None
            if status == "completed" and baseline is not None:
                external = redact.clean(
                    [compare_reports(baseline, report, base, name) for name, base in paired.items()]
                )
                report.assess(external)
                saved_manifest = {**report.manifest, "baseline_comparisons": external}
            self.store.finish(uid, owner, status, report.summary, manifest=saved_manifest)
            updated = self.store.get(uid)
            report.status = status
            report.finished = updated["finished"]
            return report
        except BaseException as error:
            self.store.finish(uid, owner, "paused", {}, type(error).__name__)
            raise
        finally:
            pulse.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await pulse

    def run(self, plan: Plan, **kwargs) -> Report:
        return asyncio.run(self.run_async(plan, **kwargs))

    def replay(self, run_id: str, agent: str, task_id: str, trial: int = 1) -> Result:
        """Read a trial with the same repeat agreement and weights as its report."""
        weights = self.store.get(run_id)["manifest"]["plan"]["weights"]
        rows = self.store.results(run_id, agent_task=(agent, task_id))
        summarize_final(rows, weights)
        for result in rows:
            if result.trial == trial:
                return result
        raise KeyError("Recorded trial not found")
