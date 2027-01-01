"""Derived analysis for two completed reports. Never dispatches a model or a tool."""

from __future__ import annotations

from fractions import Fraction as Ratio
from math import fsum
from random import Random
from typing import Literal, Self

from pydantic import Field, model_validator

from .divergence import Loss, regression_details
from .metrics import check_gate, decimal_total, group_by, stats
from .models import Fraction, Gate, Id, Result, Strict
from .report import Report, compare_reports

MIN_TASKS = 8
RESAMPLES = 4096
SEED = 20270101


class Scenario(Strict):
    """A hypothetical workload, never a change to execution or billing controls."""

    monthly_trials: int | None = Field(default=None, strict=True, ge=1, le=1_000_000_000)
    monthly_cap_usd: float | None = Field(default=None, ge=0, le=1_000_000_000)
    require_continuity: bool = True

    @model_validator(mode="after")
    def complete(self) -> Self:
        if self.monthly_cap_usd is not None and self.monthly_trials is None:
            raise ValueError("Set monthly_trials when supplying a monthly cap")
        return self


class Interval(Strict):
    lower: float
    upper: float
    level: float = 0.95
    resamples: int = RESAMPLES
    seed: int = SEED


def task_interval(deltas: list[float]) -> Interval | None:
    """Central percentile interval from resampling paired task deltas with replacement.

    Input is in task ID order. The RNG is local and uses the reproducible random()
    sequence. Both endpoints round outward to avoid interpolation across discrete values.
    """
    n = len(deltas)
    if n < MIN_TASKS:
        return None
    if min(deltas) == max(deltas):
        return Interval(lower=deltas[0], upper=deltas[0])
    uniform = Random(SEED).random
    estimates = sorted(
        fsum(deltas[int(uniform() * n)] for _ in range(n)) / n for _ in range(RESAMPLES)
    )
    index = (RESAMPLES - 1) // 40
    return Interval(lower=estimates[index], upper=estimates[-index - 1])


class Side(Strict):
    run_id: Id
    agent: Id
    repeats: int
    trials: int
    success: Fraction | None
    agreement: Fraction | None
    mean_ms: float | None
    mean_usd: float | None
    unknown_costs: int
    held_usd: float
    monthly_usd: float | None
    within_cap: bool | None


class Analysis(Strict):
    method: Literal["paired-tasks-v1"] = "paired-tasks-v1"
    baseline: Side
    candidate: Side
    matched: int
    coverage: Fraction
    added: list[Id]
    removed: list[Id]
    changed: list[Id]
    changed_settings: list[str]
    improvements: list[Id]
    regressions: list[Loss]
    ties: int
    delta: float | None
    interval: Interval | None
    minimum_tasks: int = MIN_TASKS
    tradeoff: Literal["baseline", "candidate", "equal", "tradeoff", "unknown"]
    scenario: Scenario
    gate: dict
    decision: Literal["pass", "review", "block"]
    reasons: list[str]


def _side(
    report: Report, groups: dict[str, list[Result]], diff: dict, scenario: Scenario, old: bool
) -> Side:
    results = [r for task in diff["tasks"] for r in groups[task["task_id"]]]
    observed = stats(results)
    name = diff["baseline" if old else "candidate"]
    key = "before" if old else "after"
    # A reservation without a settled charge cannot support a spending estimate.
    mean = diff["cost_usd"][key] if not observed["held_usd"] else None
    projected = None
    within = None
    if mean is not None and scenario.monthly_trials is not None:
        # Rebuild from the recorded per-trial decimal amounts. A 0.1 + 0.2 rounding
        # artifact must not put an exactly-on-budget workload over its cap.
        amount = decimal_total(row.cost_usd for row in results if row.cost_usd is not None)
        forecast = amount * scenario.monthly_trials / len(results)
        projected = float(forecast)
        if scenario.monthly_cap_usd is not None:
            within = forecast <= Ratio(str(scenario.monthly_cap_usd))
    return Side(
        run_id=report.id,
        agent=name,
        repeats=report.manifest["plan"]["repeats"],
        trials=observed["count"],
        success=diff["success"][key],
        agreement=observed["stability"],
        mean_ms=diff["time_ms"][key],
        mean_usd=mean,
        unknown_costs=observed["unknown_cost_count"],
        held_usd=observed["held_usd"],
        monthly_usd=projected,
        within_cap=within,
    )


def _tradeoff(a: Side, b: Side) -> Literal["baseline", "candidate", "equal", "tradeoff", "unknown"]:
    if a.mean_usd is None or b.mean_usd is None or a.success is None or b.success is None:
        return "unknown"
    if a.success == b.success and a.mean_usd == b.mean_usd:
        return "equal"
    if a.success >= b.success and a.mean_usd <= b.mean_usd:
        return "baseline"
    if b.success >= a.success and b.mean_usd <= a.mean_usd:
        return "candidate"
    return "tradeoff"


def analyze(
    before: Report,
    after: Report,
    base: str | None = None,
    candidate: str | None = None,
    *,
    gate: Gate | None = None,
    scenario: Scenario | None = None,
) -> Analysis:
    """Compare unchanged tasks, recompute the gate and test an optional workload scenario."""
    scenario = scenario or Scenario()
    policy = gate or Gate()
    diff = compare_reports(before, after, base, candidate)
    a = [r for r in before.results if r.agent == diff["baseline"]]
    b = [r for r in after.results if r.agent == diff["candidate"]]
    left = group_by(a, "task_id")
    right = group_by(b, "task_id")
    baseline = _side(before, left, diff, scenario, True)
    current = _side(after, right, diff, scenario, False)
    gate_result = check_gate(stats(b), policy, diff)
    losses = regression_details(a, b, diff)
    blockers = []
    review = []
    if not gate_result["passed"]:
        blockers.append("quality_gate")
    if current.within_cap is False:
        blockers.append("monthly_cap")
    elif scenario.monthly_cap_usd is not None and current.within_cap is None:
        review.append("unknown_spend")
    if scenario.require_continuity and (diff["removed"] or diff["changed"]):
        review.append("incomplete_baseline")
    # Forecasts use paired tasks only. An unresolved reservation on a newly added
    # or edited task still belongs to the candidate under review.
    if any(row.held_usd for row in b):
        review.append("unsettled_spend")
    if baseline.run_id == current.run_id and baseline.agent == current.agent:
        review.append("same_selection")

    return Analysis(
        baseline=baseline,
        candidate=current,
        matched=diff["matched"],
        coverage=diff["matched"] / len(left),
        added=diff["added"],
        removed=diff["removed"],
        changed=diff["changed"],
        changed_settings=[c["field"] for c in diff["configuration"]],
        improvements=diff["improvements"],
        regressions=losses,
        ties=diff["matched"] - len(losses) - len(diff["improvements"]),
        delta=diff["success"]["delta"],
        interval=task_interval([t["delta"] for t in diff["tasks"]]),
        tradeoff=_tradeoff(baseline, current),
        scenario=scenario,
        gate=gate_result,
        decision="block" if blockers else "review" if review else "pass",
        reasons=blockers + review,
    )
