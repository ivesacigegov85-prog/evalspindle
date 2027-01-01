from __future__ import annotations

from typing import Any

from pydantic import Field

from ..evaluators.checks import weighted
from ..storage.database import Store
from .metrics import check_gate, compare, group_by, stability, summarize
from .models import Gate, Result, Strict, canonical, digest


class Report(Strict):
    format_version: int = 1
    id: str
    label: str
    status: str
    created: str
    finished: str | None
    signature: str
    total: int
    completed: int
    error: str | None
    manifest: dict[str, Any]
    summary: dict[str, Any]
    results: list[Result]
    comparisons: list[dict]
    gates: dict[str, dict] = Field(default_factory=dict)
    exposure: dict[str, float]

    def require_complete(self) -> None:
        """Reject partial or inconsistent evidence before using it for a release gate."""
        if self.format_version != 1 or self.status != "completed" or self.completed != self.total:
            raise ValueError("A completed, supported report is required")
        try:
            plan = self.manifest["plan"]
            names = {a["name"] for a in plan["agents"]}
            tasks = {t["id"]: t["version"] for t in plan["suite"]["tasks"]}
            repeats = plan["repeats"]
            hashes = self.manifest["task_hashes"]
            if (
                type(repeats) is not int
                or repeats < 1
                or len(names) != len(plan["agents"])
                or len(tasks) != len(plan["suite"]["tasks"])
                or set(hashes) != set(tasks)
                or self.total < 1
                or self.total != len(names) * len(tasks) * repeats
                or self.total != len(self.results)
            ):
                raise ValueError("Report does not contain the planned trial matrix")
            if any(digest(t) != hashes[t["id"]] for t in plan["suite"]["tasks"]):
                raise ValueError(
                    "Cannot reproduce the report task fingerprint. Check for redaction."
                )
            for name in names:
                settings(self, name)
            seen = set()
            for row in self.results:
                key = (row.agent, row.task_id, row.trial)
                if (
                    key in seen
                    or row.agent not in names
                    or not 1 <= row.trial <= repeats
                    or row.version != tasks.get(row.task_id)
                    or row.task_hash != hashes.get(row.task_id)
                ):
                    raise ValueError("Unexpected, duplicate or mismatched trial in report")
                seen.add(key)
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("Report manifest is missing required comparison fields") from exc

    @classmethod
    def read(cls, store: Store, run_id: str) -> Report:
        row = store.get(run_id)
        results = store.results(run_id)
        summarize_final(results, row["manifest"]["plan"]["weights"])
        row["summary"] = summarize(results)
        external = row["manifest"].pop("baseline_comparisons", [])
        report = cls(**row, results=results, comparisons=[], exposure=store.exposure(run_id=run_id))
        report.assess(external)
        return report

    def assess(self, external: list[dict]) -> None:
        """The first agent is the reference within a run. External baselines take priority."""
        agents = list(self.summary["agents"])
        self.comparisons = [
            compare_reports(self, self, agents[0], other) for other in agents[1:]
        ] + external
        comparisons = {c["candidate"]: c for c in self.comparisons}
        policy = Gate.model_validate(self.manifest["plan"]["gate"])
        for name, summary in self.summary["agents"].items():
            diff = comparisons.get(name)
            gate = policy
            if diff is None and len(agents) > 1 and name == agents[0]:
                gate = gate.model_copy(update={"max_drop": None})
            self.gates[name] = check_gate(summary, gate, diff)
            if self.completed != self.total:
                self.gates[name]["passed"] = False
                self.gates[name]["failures"].append("Run is incomplete")


def settings(report: Report, name: str) -> dict[str, str]:
    """Use public version labels and digests. Never include raw instructions or arguments."""
    manifest = report.manifest
    plan = manifest["plan"]
    agent = next(a for a in plan["agents"] if a["name"] == name)
    env = manifest["environment"]
    fields = {
        k: str(agent[k])
        for k in (
            "adapter",
            "model",
            "revision",
            "prompt_version",
            "prompt_hash",
            "max_output_tokens",
            "command_hash",
            "target",
        )
        if agent.get(k) is not None
    }
    if agent.get("endpoint"):
        fields["endpoint_hash"] = digest(agent["endpoint"])
    for key in ("repeats", "concurrency", "retries", "weights", "run_usd", "daily_usd"):
        fields[key] = canonical(plan[key])
    for key in ("engine", "python", "system", "architecture"):
        fields[key] = env[key]
    if "turn_protocol" in env:
        fields["turn_protocol"] = env["turn_protocol"]
    for key, version in manifest["plugins"].items():
        fields["plugin." + key] = version
    fields["dependencies_hash"] = digest(env["dependencies"])
    if plan["judge"]:
        fields["judge_hash"] = digest(plan["judge"])
    return fields


def compare_reports(
    before: Report, after: Report, base: str | None = None, candidate: str | None = None
) -> dict[str, Any]:
    """Pair identical tasks and record configuration changes without attributing causality."""
    diff = compare(before.results, after.results, base, candidate)
    a = settings(before, diff["baseline"])
    b = settings(after, diff["candidate"])
    diff.update(
        before_id=before.id,
        after_id=after.id,
        configuration=[
            {"field": k, "before": a.get(k), "after": b.get(k)}
            for k in sorted(a.keys() | b.keys())
            if a.get(k) != b.get(k)
        ],
    )
    return diff


def summarize_final(results: list[Result], weights: dict) -> None:
    for agent in group_by(results, "agent").values():
        for group in group_by(agent, "task_hash").values():
            stability_score = stability(group)
            for row in group:
                row.dimensions["stability"] = stability_score
                row.score = weighted(row.dimensions, weights)
