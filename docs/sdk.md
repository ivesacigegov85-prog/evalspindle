# Python SDK

The stable import surface for this candidate is `evalspindle`. Importing the SDK does not start a server, create an account or issue a model request. `Store()` creates tables on first use. Use a context manager to release connections.

## Run and inspect

```python
from evalspindle import AgentSpec, Engine, Plan, Report, Store, builtin
from evalspindle.reports.export import write_reports

plan = Plan(
    suite=builtin("tools"),
    agents=[AgentSpec.local(), AgentSpec.local("quick")],
    repeats=2,
    concurrency=3,
    label="Local tool contract",
)

with Store("artifacts/tools.sqlite") as store:
    runner = Engine(store)
    print(runner.quote(plan))
    report = runner.run(plan)
    print(report.summary["agents"])
    for name, decision in report.gates.items():
        print(name, decision["passed"], decision["warnings"])
    print(runner.replay(report.id, "reference", "meter-total").output)
    assert Report.read(store, report.id) == report
    write_reports(report, "artifacts/tools")
```

A trial is one agent, one task and one repeat, including any retries. A full run persists completed trials in a fixed enumeration order even when worker completion order varies. Store the JSON artifact for deterministic re-export. `Engine.replay` returns a recorded `Result`. Calling `run` again without `resume` starts a new execution.

## Construct and serialize a task

```python
from evalspindle import Plan, Rule, Suite, Task, dump_suite, parse_suite

task = Task(
    id="city",
    name="Return the city",
    description="Return the value without changing capitalization.",
    input={"value": "Lima"},
    expected="Lima",
    rules=[Rule(kind="equals")],
)
suite = Suite(name="Labels", tasks=[task])
text = dump_suite(suite, "yaml")
assert parse_suite(text) == suite
plan = Plan(suite=suite)
```

Use `load_suite(path)` to read UTF-8 YAML or JSON. `builtin("starter")` selects ten examples. `builtin("core").select(["tag-scan", "meter-total"])` filters the full pack. `Task.fingerprint` covers the normalized definition, including rules and limits.

## Async progress and cooperative pause

Use `run_async` in a running event loop. A callback runs synchronously after the checkpoint commits. Keep it fast. An exception in a callback stops the run and leaves a resumable checkpoint.

```python
import asyncio
from evalspindle import Engine, Plan, Store, builtin

async def evaluate():
    stop = asyncio.Event()
    plan = Plan(suite=builtin(), concurrency=1)

    def on_progress(tick):
        print(tick.run_id, tick.completed, tick.total, tick.result.status)
        if tick.completed == 4:
            stop.set()

    with Store(":memory:") as store:
        engine = Engine(store)
        first = await engine.run_async(plan, progress=on_progress, stop=stop)
        assert first.status == "paused" and first.completed == 4
        final = await engine.run_async(plan, resume=first.id)
        assert final.completed == 36

asyncio.run(evaluate())
```

In a notebook use `await evaluate()` in place of `asyncio.run`. In-flight trials finish on pause. A timeout cancels the timed operation and records a timeout result. Completed failures are checkpoints too. Resume verifies the plan, engine version, price cards and registered extension versions. Supply the same plugin code and environment. A 45-second worker lease prevents ordinary concurrent resumes. An unresolved hold or a partially settled network trial prevents automatic redispatch.

## Paired comparison

```python
from evalspindle import AgentSpec, Engine, Gate, Plan, Scenario, Store, analyze, builtin, compare_reports

with Store(":memory:") as store:
    engine = Engine(store)
    first = engine.run(Plan(suite=builtin("extraction")))
    later = engine.run(
        Plan(suite=builtin("extraction"), agents=[AgentSpec.local("quick")],
             gate=Gate(min_success=0.9, max_drop=0)),
        baseline=first,
    )
    diff = compare_reports(first, later)
    assert diff["regressions"] == ["tag-scan"]
    assert not later.gates["quick"]["passed"]

    brief = analyze(first, later, "reference", "quick", scenario=Scenario(monthly_trials=2500))
    assert brief.decision == "block"
    assert brief.regressions[0].task_id == "tag-scan"
    assert brief.regressions[0].difference is not None
```

Supply `base` and `candidate` for reports with more than one agent. `compare(before.results, after.results, base, candidate)` is the lower-level, results-only API. `check_gate(summary, gate, diff)` evaluates a policy. A completed status describes execution, while the gate expresses the quality decision. Configuration differences include public version labels and hashes. They are evidence of a change, without causal attribution.

Use `analyze` to apply a fresh policy to completed reports. Serialize its typed result with `model_dump_json()`. The [analysis guide](analysis.md) covers the interval, workload assumptions and cases requiring review. To inspect a specific pair of repeats, use `first_difference(before_result, after_result)` on the same task definition. The returned pointers identify public events in those results. A null return means the compared events match.

For external models, present `engine.quote(plan)` to the operator before requesting approval. Pass the reviewed approval string via `approval=` only after explicit consent. Do not automatically copy it into the execution path. See [pricing](pricing.md), [adapters](adapters.md) and [the runnable SDK example](../examples/quickstart.py).

## Repeatability

Call `diagnose_stability(report, agent=None, policy=RepeatPolicy())` on a complete report. The [repeatability guide](stability.md) shows how to select an agent, check a minimum number of repeats and distinguish varying outputs from varying correctness.
