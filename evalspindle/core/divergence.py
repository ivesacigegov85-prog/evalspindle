"""Locate the first differing public action in two recorded trials."""

from __future__ import annotations

from collections import Counter
from itertools import zip_longest

from .metrics import group_by
from .models import Event, Id, Result, Strict, canonical

# Inputs and settings have separate comparisons. Clocks, billing, judges and retry
# bookkeeping would otherwise hide an actual change in an answer or tool request.
BEHAVIOR = frozenset(
    {
        "output",
        "tool_call",
        "tool_result",
        "file_change",
        "state_change",
        "blocked",
        "error",
        "timeout",
        "checks",
    }
)


class EventPointer(Strict):
    seq: int
    kind: str


class Divergence(Strict):
    position: int
    baseline: EventPointer | None
    candidate: EventPointer | None


class Loss(Strict):
    task_id: Id
    delta: float
    baseline_trial: int
    trial: int
    status: str
    failed_kinds: list[str]
    difference: Divergence | None


def _pointer(event: Event | None) -> EventPointer | None:
    return EventPointer(seq=event.seq, kind=event.kind) if event is not None else None


def first_difference(before: Result, after: Result) -> Divergence | None:
    """Compare public events by position, ignoring timestamps and envelope metadata.

    Return pointers only. Opening recorded payloads is a separate, explicit action.
    """
    if (before.task_id, before.task_hash) != (after.task_id, after.task_hash):
        raise ValueError("The trials must have the same task and definition")
    left = (e for e in before.events if e.kind in BEHAVIOR)
    right = (e for e in after.events if e.kind in BEHAVIOR)
    for index, (a, b) in enumerate(zip_longest(left, right), start=1):
        if a is None or b is None or a.kind != b.kind or canonical(a.data) != canonical(b.data):
            return Divergence(position=index, baseline=_pointer(a), candidate=_pointer(b))
    return None


def regression_details(before: list[Result], after: list[Result], diff: dict) -> list[Loss]:
    """Show one reproducible contrast per loss, never infer a cause from it."""
    left = group_by([r for r in before if r.agent == diff["baseline"]], "task_id")
    right = group_by([r for r in after if r.agent == diff["candidate"]], "task_id")
    losses = []
    for task in diff["tasks"]:
        if task["delta"] >= 0:
            continue
        task_id = task["task_id"]
        # A negative delta guarantees at least one baseline pass and candidate failure.
        success = min((r for r in left[task_id] if r.status == "passed"), key=lambda r: r.trial)
        rows = right[task_id]
        first = min((r for r in rows if r.status != "passed"), key=lambda r: r.trial)
        failures = Counter(check.kind for r in rows for check in r.checks if not check.passed)
        losses.append(
            Loss(
                task_id=task_id,
                delta=task["delta"],
                baseline_trial=success.trial,
                trial=first.trial,
                status=first.status,
                failed_kinds=sorted(failures, key=lambda k: (-failures[k], k)),
                difference=first_difference(success, first),
            )
        )
    return sorted(losses, key=lambda loss: (loss.delta, loss.task_id))
