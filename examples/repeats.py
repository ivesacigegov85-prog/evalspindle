"""Produce a real 3/4 run with a reproducible intermittent error. No model required."""

from itertools import count
from pathlib import Path

from evalspindle import (
    AgentSpec,
    Engine,
    Plan,
    Registry,
    Reply,
    Report,
    Store,
    Turn,
    diagnose_stability,
    load_suite,
)
from evalspindle.reports.export import write_reports
from evalspindle.reports.reliability import stability_markdown


def run_demo(store: Store) -> Report:
    attempts = count(1)
    registry = Registry()

    async def counter(turn: Turn, agent: AgentSpec, remaining: int) -> Reply:
        values = turn.input["values"]
        # Simulate dropping the last batch on the second request.
        return Reply(output=sum(values[:-1] if next(attempts) == 2 else values))

    registry.adapter("counter", counter, version="1")
    plan = Plan(
        suite=load_suite(Path(__file__).with_name("total.yaml")),
        agents=[AgentSpec(name="intermittent", adapter="counter")],
        repeats=4,
        concurrency=1,
        label="Dropped batch · repeatability demo",
    )
    return Engine(store, registry).run(plan)


def main():
    with Store() as store:
        report = run_demo(store)
    diagnosis = diagnose_stability(report)
    group = diagnosis.groups[0]
    assert (group.passed, group.first_non_pass, diagnosis.decision) == (3, 2, "block")
    target = Path("artifacts/repeats")
    write_reports(report, target)
    print(stability_markdown(diagnosis))
    print(f"evalspindle stability {target.as_posix()}/report.json --enforce")
    print(f"evalspindle replay {report.id} {group.task_id} --agent {group.agent} --trial 2")


if __name__ == "__main__":
    main()
