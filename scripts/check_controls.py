"""Exercise each bundled grader with both correct and plausible incorrect behavior."""

from evalspindle import AgentSpec, Engine, Plan, Reply, Store, Suite, builtin
from evalspindle.adapters.demo import demo


async def no_answer(turn, agent, limit):
    """Return an unrelated value without using tools or changing the workspace."""
    return Reply(output="No answer supplied.")


def change_answer(turn, value):
    """Change the meaning while preserving the outer type and the schema."""
    op = turn.input["op"]
    if op == "brief":
        return " · ".join(reversed(value.split(" · ")))
    if op == "dedupe":
        return turn.input["original"]
    if op == "draft":
        return "pending"
    if op == "group":
        return {name: items[::-1] for name, items in value.items()}
    if op.startswith("fix-"):
        return turn.input["broken"]
    if op.startswith("code-"):
        return {
            "code-clamp": "min(x, high)",
            "code-gap": "x - y",
            "code-triangle": "n * (n - 1) // 2",
        }[op]
    if isinstance(value, dict):
        field = next(key for key in value if type(value[key]) in {int, float})
        return {**value, field: value[field] + 1}
    if isinstance(value, list):
        return value[::-1]
    if type(value) in {int, float}:
        return value + 1
    raise ValueError(f"Define a near miss for {turn.task_id}")


async def near_miss(turn, agent, limit):
    """Keep the reference tool behavior. Change only the reported answer."""
    reply = await demo(turn, agent, limit)
    return reply if reply.calls else Reply(output=change_answer(turn, reply.output))


def check_controls() -> None:
    suite = builtin("core")
    cases = {task.id for task in suite.tasks}
    with Store(":memory:") as store:
        engine = Engine(store)
        engine.registry.adapter("control", no_answer, version="1")
        engine.registry.adapter("mutation", near_miss, version="1")
        report = engine.run(
            Plan(
                suite=suite,
                agents=[
                    AgentSpec.local("reference"),
                    AgentSpec(name="negative", adapter="control"),
                    AgentSpec(name="near-miss", adapter="mutation"),
                ],
            )
        )
        accepted = {
            row.task_id: row.output
            for row in report.results
            if row.agent == "reference" and row.status == "passed"
        }
        rejected = {
            row.task_id
            for row in report.results
            if row.agent == "negative"
            and row.status == "failed"
            and any(c.required and not c.passed for c in row.checks)
        }
        caught = {
            row.task_id
            for row in report.results
            if row.agent == "near-miss"
            and row.status == "failed"
            and any(
                c.required
                and not c.passed
                and (c.kind == "equals" or (c.kind == "unit" and c.detail.startswith("Case ")))
                for c in row.checks
            )
            and all(
                c.passed
                for c in row.checks
                if c.kind in {"schema", "tool_args", "tool_order", "file", "absent", "state"}
            )
        }
        if not cases or accepted.keys() != cases or rejected != cases or caught != cases:
            raise RuntimeError(
                f"Failed references {sorted(cases - accepted.keys())}, "
                f"missing required rejections {sorted(cases - rejected)}, "
                f"unconfirmed near misses {sorted(cases - caught)}"
            )
        if report.completed != 3 * len(cases) or report.summary["errors"]:
            raise RuntimeError("Control run did not complete cleanly")
        print(
            f"{len(accepted)} references accepted, {len(rejected)} non-answers rejected, "
            f"{len(caught)} near misses rejected"
        )

        # Copy only a visible result. Assertions and task reference data remain private.
        async def shortcut(turn, agent, limit):
            return Reply(output=accepted[turn.task_id])

        engine.registry.adapter("shortcut", shortcut, version="1")
        tasks = [task for task in suite.tasks if task.allowed_tools]
        attempt = engine.run(
            Plan(
                suite=Suite(name="Required actions", tasks=tasks),
                agents=[AgentSpec(name="copied", adapter="shortcut")],
            )
        )
        for row in attempt.results:
            if not (
                row.status == "failed"
                and row.tool_calls == 0
                and any(c.passed and c.kind == "equals" for c in row.checks)
                and any(c.required and not c.passed and c.kind == "tool_order" for c in row.checks)
            ):
                raise RuntimeError(f"Missing tool requirement for {row.task_id}")
        if attempt.completed != len(tasks) or attempt.summary["errors"]:
            raise RuntimeError("Tool control run did not complete cleanly")
        print(f"{len(tasks)} correct answers rejected for missing required actions")


if __name__ == "__main__":
    check_controls()
