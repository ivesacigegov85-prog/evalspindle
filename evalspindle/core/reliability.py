"""Diagnose repeatability from completed evidence without executing an agent."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Literal

from pydantic import Field

from .metrics import stability
from .models import Fraction, Id, Result, Status, Strict
from .report import Report


class RepeatPolicy(Strict):
    """Thresholds apply independently of the plan's correctness gate."""

    min_repeats: int = Field(default=2, ge=2, le=1000, strict=True)
    max_flaky: int = Field(default=0, ge=0, le=50000, strict=True)
    min_agreement: Fraction = 0


Verdict = Literal["flaky", "never_passed", "always_passed", "insufficient"]


class TaskStability(Strict):
    agent: Id
    task_id: Id
    version: Id
    trials: int
    passed: int
    statuses: dict[Status, int]
    verdict: Verdict
    outcomes: int
    agreement: Fraction | None
    first_pass: int | None
    first_non_pass: int | None
    first_different: int | None


class StabilityReport(Strict):
    run_id: Id
    policy: RepeatPolicy
    decision: Literal["pass", "block", "review"]
    repeats: int
    flaky: int
    never_passed: int
    always_passed: int
    insufficient: int
    below_agreement: int
    groups: list[TaskStability]


def _describe(trials: list[Result]) -> TaskStability:
    trials.sort(key=lambda r: r.trial)
    first = trials[0]
    counts = Counter(row.status for row in trials)
    passed = counts["passed"]
    verdict: Verdict
    if len(trials) == 1:
        verdict = "insufficient"
    elif not passed:
        verdict = "never_passed"
    elif passed == len(trials):
        verdict = "always_passed"
    else:
        verdict = "flaky"
    return TaskStability(
        agent=first.agent,
        task_id=first.task_id,
        version=first.version,
        trials=len(trials),
        passed=passed,
        statuses=dict(sorted(counts.items())),
        verdict=verdict,
        outcomes=len({r.outcome_hash for r in trials}),
        agreement=stability(trials),
        first_pass=next((r.trial for r in trials if r.status == "passed"), None),
        first_non_pass=next((r.trial for r in trials if r.status != "passed"), None),
        first_different=next(
            (r.trial for r in trials if r.outcome_hash != first.outcome_hash), None
        ),
    )


def diagnose_stability(
    report: Report, agent: str | None = None, *, policy: RepeatPolicy | None = None
) -> StabilityReport:
    """Group by agent and pinned task. Never pool different agents' repeat counts.

    A flaky group contains both a pass and a non-pass. Agreement is the largest
    share of a single recorded outcome. A consistent failure can score 100%.
    """
    report.require_complete()
    rule = policy or RepeatPolicy()
    by_task: dict[tuple[str, str], list[Result]] = defaultdict(list)
    for row in report.results:
        if agent is None or row.agent == agent:
            by_task[row.agent, row.task_id].append(row)
    if not by_task:
        raise ValueError("Selected agent is absent from the report")
    groups = [_describe(rows) for rows in by_task.values()]
    priority = {"flaky": 0, "never_passed": 1, "insufficient": 2, "always_passed": 3}
    groups.sort(key=lambda g: (priority[g.verdict], g.agreement or 0, g.agent, g.task_id))
    counts = Counter(g.verdict for g in groups)
    below = sum(g.agreement is not None and g.agreement < rule.min_agreement for g in groups)
    repeats = groups[0].trials
    decision: Literal["pass", "block", "review"] = "pass"
    if below or counts["flaky"] > rule.max_flaky:
        decision = "block"
    elif repeats < rule.min_repeats:
        decision = "review"
    return StabilityReport(
        run_id=report.id,
        policy=rule,
        decision=decision,
        repeats=repeats,
        flaky=counts["flaky"],
        never_passed=counts["never_passed"],
        always_passed=counts["always_passed"],
        insufficient=counts["insufficient"],
        below_agreement=below,
        groups=groups,
    )
