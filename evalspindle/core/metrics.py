"""Transparent aggregates with complete-case totals and paired regression checks."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from fractions import Fraction
from math import fsum
from statistics import fmean
from typing import Any

from .models import Gate, Result, Usage


def total(values: Iterable) -> Any:
    raw = list(values)
    if not raw or None in raw:
        return None
    # Keep counters exact. Ordinary float summation differs across Python versions.
    return fsum(raw) if any(isinstance(v, float) for v in raw) else sum(raw)


def decimal_total(values: Iterable[float]) -> Fraction:
    """Sum the recorded decimal values independently of the caller's decimal context."""
    return sum((Fraction(str(v)) for v in values), Fraction())


def mean(values: Iterable) -> float | None:
    raw = [v for v in values if v is not None]
    return fmean(raw) if raw else None


def aggregate_usage(items: list[Usage]) -> Usage:
    return Usage(**{k: total(getattr(i, k) for i in items) for k in Usage.model_fields})


def stability(results: list[Result]) -> float | None:
    if len(results) < 2:
        return None
    return Counter(r.outcome_hash for r in results).most_common(1)[0][1] / len(results)


def stats(results: list[Result]) -> dict[str, Any]:
    n = len(results)
    statuses = Counter(r.status for r in results)
    cost = total(r.cost_usd for r in results)
    durations = sorted(r.elapsed_ms for r in results)
    grouped: dict[tuple[str, str], list[Result]] = defaultdict(list)
    for r in results:
        grouped[r.agent, r.task_hash].append(r)
    stable = mean(stability(group) for group in grouped.values())
    scores = {
        k: mean(r.dimensions.get(k) for r in results)
        for k in ("completion", "correctness", "adherence", "tools", "efficiency", "cost")
    }
    scores["stability"] = stable
    buckets = Counter(min(int(r.score * 5), 4) for r in results)
    return {
        "count": n,
        "passed": statuses["passed"],
        "failed": n - statuses["passed"],
        "success": statuses["passed"] / n if n else None,
        "statuses": dict(statuses),
        "duration_ms": round(fsum(durations), 4),
        "mean_ms": mean(durations),
        "p95_ms": durations[n - 1 - n // 20] if n else None,
        "cost_usd": round(cost, 9) if cost is not None else None,
        "mean_usd": cost / n if cost is not None else None,
        "known_cost_usd": round(fsum(r.cost_usd for r in results if r.cost_usd is not None), 9),
        "unknown_cost_count": sum(r.cost_usd is None for r in results),
        "held_usd": round(fsum(r.held_usd for r in results), 9),
        **aggregate_usage([r.usage for r in results]).model_dump(),
        **{
            field: sum(getattr(r, field) for r in results)
            for field in ("calls", "tool_calls", "errors", "retries")
        },
        "mean_score": mean(r.score for r in results),
        "score_bins": [buckets[i] for i in range(5)],
        "stability": stable,
        "dimensions": scores,
    }


def group_by(results: list[Result], field: str) -> dict[str, list[Result]]:
    groups: dict[str, list[Result]] = defaultdict(list)
    for r in results:
        groups[getattr(r, field)].append(r)
    return groups


def summarize(results: list[Result]) -> dict[str, Any]:
    return {
        **stats(results),
        "agents": {key: stats(rows) for key, rows in group_by(results, "agent").items()},
        "tasks": {
            key: {
                "name": rows[0].task_name,
                "category": rows[0].category,
                "success": sum(r.status == "passed" for r in rows) / len(rows),
                "count": len(rows),
            }
            for key, rows in group_by(results, "task_id").items()
        },
    }


def growth(old: float | None, new: float | None) -> float | None:
    if old is None or new is None or not old:
        return None
    return float((new - old) / old)


def _task_rates(trials: list[Result], legacy: bool) -> dict[str, Any]:
    if legacy:
        return stats(trials)
    # Work with integer pass counts and the recorded decimal amounts. Average each
    # task first, then round only the public numbers. Distinct mixes of repeats can
    # otherwise turn an exact tie into a small win or loss.
    n = len(trials)
    costs = [r.cost_usd for r in trials if r.cost_usd is not None]
    return {
        "count": n,
        "success": Fraction(sum(r.status == "passed" for r in trials), n),
        "mean_ms": decimal_total(r.elapsed_ms for r in trials) / n,
        "mean_usd": decimal_total(costs) / n if len(costs) == n else None,
    }


def compare(
    before: list[Result],
    after: list[Result],
    base: str | None = None,
    candidate: str | None = None,
    *,
    _legacy: bool = False,
) -> dict[str, Any]:
    """Compare matched definitions only. Every task gets one vote regardless of repeats."""

    def subset(rows: list[Result], agent: str | None):
        names = {r.agent for r in rows}
        if agent is None and len(names) != 1:
            raise ValueError("Choose a single agent in each run")
        selected = [r for r in rows if agent is None or r.agent == agent]
        if not selected:
            raise ValueError("No results for that agent")
        groups = group_by(selected, "task_id")
        for group in groups.values():
            if any(row.task_hash != group[0].task_hash for row in group):
                raise ValueError("Multiple definitions of one task in a comparison")
            if not _legacy:
                group.sort(key=lambda r: r.trial)
        return groups

    a, b = subset(before, base), subset(after, candidate)
    changed = []
    rows = []
    for tid in sorted(a.keys() & b.keys()):
        if a[tid][0].task_hash != b[tid][0].task_hash:
            changed.append(tid)
            continue
        old, new = _task_rates(a[tid], _legacy), _task_rates(b[tid], _legacy)
        delta = new["success"] - old["success"]
        rows.append(
            {
                "task_id": tid,
                "name": a[tid][0].task_name,
                "version": a[tid][0].version,
                "hash": a[tid][0].task_hash,
                "before": old["success"],
                "after": new["success"],
                "delta": delta,
                "base_n": old["count"],
                "candidate_n": new["count"],
                "trace_trial": next(
                    (trial.trial for trial in b[tid] if trial.status != "passed"), b[tid][0].trial
                ),
                "old_ms": old["mean_ms"],
                "new_ms": new["mean_ms"],
                "old_usd": old["mean_usd"],
                "new_usd": new["mean_usd"],
                "reasons": list(dict.fromkeys(r.reason for r in b[tid] if r.reason)),
            }
        )

    def pair(oldkey: str, newkey: str) -> dict:
        old = total(row[oldkey] for row in rows)
        new = total(row[newkey] for row in rows)
        return {
            "before": float(old / len(rows)) if old is not None else None,
            "after": float(new / len(rows)) if new is not None else None,
            "delta": float((new - old) / len(rows))
            if old is not None and new is not None
            else None,
            "growth": growth(old, new),
        }

    return {
        "baseline": next(iter(a.values()))[0].agent,
        "candidate": next(iter(b.values()))[0].agent,
        "matched": len(rows),
        "added": sorted(b.keys() - a.keys()),
        "removed": sorted(a.keys() - b.keys()),
        "changed": changed,
        "regressions": [r["task_id"] for r in rows if r["delta"] < 0],
        "improvements": [r["task_id"] for r in rows if r["delta"] > 0],
        "success": pair("before", "after"),
        "time_ms": pair("old_ms", "new_ms"),
        "cost_usd": pair("old_usd", "new_usd"),
        "tasks": [
            {k: float(v) if isinstance(v, Fraction) else v for k, v in row.items()} for row in rows
        ],
    }


def check_gate(summary: dict, gate: Gate, diff: dict | None = None) -> dict:
    failures = []
    warnings = []
    if summary["success"] is None or summary["success"] < gate.min_success:
        failures.append(f"Success below {gate.min_success:.1%}")
    if gate.require_cost and summary["cost_usd"] is None:
        failures.append("Incomplete cost data")
    if diff is None and gate.max_drop is not None:
        failures.append("A baseline is required for the configured drop limit")
    if diff is not None:
        if not diff["matched"]:
            failures.append("No comparable task versions")
        if diff["changed"] or diff["removed"]:
            warnings.append("Task definitions changed or disappeared")
        for row in diff["tasks"]:
            if row["delta"] < 0:
                msg = f"{row['task_id']}: {row['delta'] * 100:+.1f} pp"
                if gate.max_drop is not None and -row["delta"] > gate.max_drop + 1e-12:
                    failures.append(msg)
                else:
                    warnings.append(msg)
        for metric, limit in (
            ("cost_usd", gate.max_cost_growth),
            ("time_ms", gate.max_time_growth),
        ):
            if limit is None:
                continue
            value = diff[metric]
            change = value["growth"]
            if change is not None and change > limit + 1e-12:
                warnings.append(f"{metric} increased {change:.1%} (limit {limit:.1%})")
            elif value["before"] == 0 and value["after"] is not None and value["after"] > 0:
                warnings.append(f"{metric} increased from zero")
            elif value["before"] is None or value["after"] is None:
                warnings.append(f"{metric} unavailable for comparison")
    return {
        "passed": not failures and not (gate.fail_on_warning and warnings),
        "failures": failures,
        "warnings": warnings,
        "policy": gate.model_dump(),
    }
