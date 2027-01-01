"""Run with python -m examples.quickstart from a checkout."""

from pathlib import Path

from evalspindle import AgentSpec, Engine, Plan, Report, Store, builtin, compare_reports
from evalspindle.reports.export import write_reports


def main():
    with Store(":memory:") as store:
        engine = Engine(store)
        plan = Plan(
            suite=builtin("core"),
            agents=[AgentSpec.local("reference"), AgentSpec.local("quick")],
            repeats=2,
            concurrency=4,
        )
        report = engine.run(plan)
        original = Report.read(store, report.id)
        assert original == report
        diff = compare_reports(original, report, "reference", "quick")
        assert "tag-scan" in diff["regressions"]
        print("Regressions", diff["regressions"])
        trial = engine.replay(report.id, "quick", "tag-scan")
        for event in trial.events:
            print(f"{event.ms:7.2f} ms  {event.kind}")
        directory = Path("artifacts/quickstart")
        paths = write_reports(report, directory)
        assert Report.model_validate_json((directory / "report.json").read_bytes()) == report
        print("Wrote", len(paths), "reports")


if __name__ == "__main__":
    main()
