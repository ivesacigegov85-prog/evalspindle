"""Measure offline throughput and verify deterministic outcomes on a disposable database."""

import argparse
import json
import platform
import tempfile
from pathlib import Path
from time import perf_counter

from evalspindle import AgentSpec, Engine, Plan, Report, Store, __version__, builtin
from evalspindle.reports.export import render


def profile(repeats: int, concurrency: int) -> dict:
    expected = {"reference": 36, "quick": 31, "legacy": 23}
    plan = Plan(
        suite=builtin("core"),
        agents=[AgentSpec.local(name) for name in expected],
        repeats=repeats,
        concurrency=concurrency,
    )
    with tempfile.TemporaryDirectory(prefix="evalspindle-profile-") as tmp:
        path = Path(tmp) / "bench.sqlite"
        with Store(path) as db:
            start = perf_counter()
            report = Engine(db).run(plan)
            seconds = perf_counter() - start
            if report.completed != plan.total or report.status != "completed":
                raise RuntimeError("Run incomplete")
            for name, n in expected.items():
                stats = report.summary["agents"][name]
                if stats["passed"] != n * repeats or stats["errors"] or stats["retries"]:
                    raise RuntimeError(f"Unexpected result from {name}")
                if repeats > 1 and stats["stability"] != 1:
                    raise RuntimeError(f"Unexpected variance from {name}")
            stamp = perf_counter()
            recovered = Report.read(db, report.id)
            restore_seconds = perf_counter() - stamp
            if recovered != report:
                raise RuntimeError("Recovery mismatch")
            data = render(report, "json")
            if render(Report.model_validate_json(data), "json") != data:
                raise RuntimeError("Archive mismatch")
        return {
            "version": __version__,
            "platform": platform.system(),
            "python": platform.python_version(),
            "processor": platform.machine(),
            "backend": "SQLite",
            "tasks": len(plan.suite.tasks),
            "agents": list(expected),
            "repeats": repeats,
            "concurrency": concurrency,
            "trials": plan.total,
            "passed": report.summary["passed"],
            "errors": report.summary["errors"],
            "outcome_agreement": report.summary["stability"],
            "wall_s": round(seconds, 4),
            "trials_per_second": round(plan.total / seconds, 2),
            "mean_ms": round(report.summary["mean_ms"], 4),
            "p95_ms": report.summary["p95_ms"],
            "restore_s": round(restore_seconds, 4),
            "db_bytes": path.stat().st_size,
            "report_bytes": len(data.encode()),
            "api_usd": report.summary["cost_usd"],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", default=10, type=int)
    parser.add_argument("--concurrency", default=8, type=int)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    metrics = json.dumps(profile(args.repeats, args.concurrency), indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(metrics + "\n", encoding="utf-8", newline="\n")
    print(metrics)


if __name__ == "__main__":
    main()
