"""Finite foreground schedules using monotonic target times."""

from __future__ import annotations

import time
from collections.abc import Iterator

from ..core.models import Plan
from ..core.report import Report
from .engine import Engine


def scheduled(engine: Engine, plan: Plan, count: int, interval_s: float) -> Iterator[Report]:
    if not 1 <= count <= 10000 or interval_s <= 0:
        raise ValueError("Positive schedule count and interval required")
    if any(a.adapter != "demo" for a in plan.agents) or plan.judge:
        raise ValueError(
            "Foreground schedules support local demo profiles only. Review each external quote separately"
        )
    target = time.monotonic()
    for _ in range(count):
        if (delay := target - time.monotonic()) > 0:
            time.sleep(delay)
        yield engine.run(plan)
        target = max(target + interval_s, time.monotonic())
