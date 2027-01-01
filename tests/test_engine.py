import asyncio
import os
import sys
import threading
from collections import Counter

import pytest

from evalspindle import (
    AgentSpec,
    Call,
    Engine,
    Gate,
    Plan,
    Reply,
    Report,
    Rule,
    Store,
    Tool,
    Usage,
    builtin,
    check_gate,
    compare,
)
from evalspindle.core.safety import AgentError, PolicyViolation
from evalspindle.core.workspace import Workspace
from evalspindle.storage.database import RunConflict


def install(engine, tiny, handler):
    engine.registry.adapter("fixture", handler, version="1")
    tiny.agents = [AgentSpec(name="custom", adapter="fixture")]


def test_every_benchmark(engine):
    plan = Plan(
        suite=builtin(),
        agents=[AgentSpec.local(v) for v in ("reference", "quick", "legacy")],
        repeats=2,
    )
    report = engine.run(plan)
    assert report.total == report.completed == 216 and report.status == "completed"
    agents = report.summary["agents"]
    assert [v["passed"] for v in agents.values()] == [72, 62, 46]
    assert all(v["stability"] == 1 for v in agents.values())
    assert all(v["cost_usd"] == 0 and v["input_tokens"] is None for v in agents.values())
    assert all(
        x.checks and x.events[0].kind == "init" and x.events[-1].kind == "finish"
        for x in report.results
    )
    assert report == Report.read(engine.store, report.id)
    assert len(report.comparisons[1]["regressions"]) == 13
    assert not check_gate(agents["quick"], Gate())["passed"]
    assert check_gate(agents["reference"], Gate())["passed"]
    assert not check_gate(agents["reference"], Gate(max_drop=0), report.comparisons[0])["passed"]
    assert not check_gate(agents["reference"], Gate(fail_on_warning=True), report.comparisons[0])[
        "passed"
    ]
    r = engine.replay(report.id, "reference", "duplicate-copy", 2)
    assert r == next(
        row
        for row in report.results
        if (row.agent, row.task_id, row.trial) == ("reference", "duplicate-copy", 2)
    )
    assert "copy.txt" not in r.snapshot["files"]
    assert any(e.kind == "file_change" and e.data["action"] == "removed" for e in r.events)
    with pytest.raises(KeyError):
        engine.replay(report.id, "unknown", "duplicate-copy")
    with pytest.raises(ValueError):
        compare(report.results, report.results)
    with pytest.raises(ValueError):
        compare(report.results, report.results, "unknown", "reference")


def test_replay_includes_agreement_and_saved_weights(engine, tiny):
    answers = iter(["hello", "miss", "hello"])

    async def answer(turn, agent, limit):
        return Reply(output=next(answers))

    install(engine, tiny, answer)
    tiny.repeats = 3
    tiny.concurrency = 1
    tiny.weights = {"stability": 7.5, "efficiency": 0, "correctness": 0.25}
    report = engine.run(tiny)
    tiny.weights.clear()
    assert report.results[1].status == "failed"
    for expected in report.results:
        item = engine.replay(report.id, expected.agent, expected.task_id, expected.trial)
        assert item.dimensions["stability"] == 2 / 3
        assert item == expected
    assert engine.store.get(report.id)["completed"] == 3


def test_replay_distinguishes_case_and_wildcards(engine, tiny):
    tiny.suite.tasks[0].id = "case_a"
    tiny.suite.tasks.extend(
        tiny.suite.tasks[0].model_copy(update={"id": name}) for name in ("caseXa", "CASE_A")
    )
    report = engine.run(tiny)
    assert engine.store.results(report.id, agent_task=("reference", "case_a")) == [
        report.results[0]
    ]
    with pytest.raises(KeyError):
        engine.replay(report.id, "Reference", "case_a")


def test_prompt_and_task_versions(engine):
    one = Plan(suite=builtin("tag-scan"))
    two = Plan(
        suite=builtin("tag-scan"),
        agents=[AgentSpec.local(prompt="Preserve case", prompt_version="2")],
    )
    old = engine.run(one)
    new = engine.run(two)
    diff = compare(old.results, new.results)
    assert diff["regressions"] == ["tag-scan"] and diff["matched"] == 1
    assert compare(new.results, old.results)["improvements"] == ["tag-scan"]
    assert not check_gate(new.summary, Gate(max_drop=0.10), diff)["passed"]
    two.suite.tasks[0].description += " change"
    revised = engine.run(two)
    mismatch = compare(new.results, revised.results)
    assert mismatch["changed"] == ["tag-scan"] and mismatch["matched"] == 0
    assert not check_gate(new.summary, Gate(), mismatch)["passed"]


async def test_isolated_concurrency_and_resume(engine, tiny):
    active = peak = 0

    async def slow(turn, agent, limit):
        nonlocal active, peak
        active += 1
        peak = max(active, peak)
        await asyncio.sleep(0.001)
        active -= 1
        return Reply(output=turn.input["value"])

    install(engine, tiny, slow)
    tiny.repeats = 12
    tiny.concurrency = 3
    stop = threading.Event()
    ticks = []

    def progress(p):
        ticks.append(p.completed)
        if p.completed == 3:
            stop.set()

    first = await engine.run_async(tiny, progress=progress, stop=stop)
    assert first.status == "paused" and first.completed < 12 and peak == 3
    changed = tiny.model_copy(update={"retries": 1})
    with pytest.raises(RunConflict):
        await engine.run_async(changed, resume=first.id)
    final = await engine.run_async(tiny, progress=progress, resume=first.id)
    assert final.completed == 12 and final.status == "completed"
    assert final.results[0].events == first.results[0].events
    assert ticks == list(range(1, 13))
    assert final.summary["cost_usd"] is None and final.summary["unknown_cost_count"] == 12
    with pytest.raises(RunConflict):
        await engine.run_async(tiny, resume=first.id)


@pytest.mark.parametrize("budget", [0, 2])
def test_tool_visibility_is_trial_scoped(engine, tiny, budget):
    seen = []

    async def responder(turn, agent, limit):
        seen.append((list(turn.tools), len(turn.observations)))
        if turn.tools:
            return Reply(calls=[Call(name="list")])
        if len(seen) == budget + 1:
            raise AgentError("transient")
        return Reply(output="hello")

    install(engine, tiny, responder)
    task = tiny.suite.tasks[0]
    task.allowed_tools = ["list"]
    task.limits.max_tools = budget
    tiny.retries = 1
    row = engine.run(tiny).results[0]
    assert row.status == "passed" and row.retries == 1
    assert row.tool_calls == budget
    assert seen == [(["list"], i) for i in range(budget)] + [([], budget), ([], 0)]
    assert task.allowed_tools == ["list"]


def test_turn_protocol_is_part_of_plan_identity(engine, tiny, monkeypatch):
    from evalspindle.core import pricing
    from evalspindle.core.report import compare_reports

    report = engine.run(tiny)
    assert report.manifest["environment"]["turn_protocol"] == pricing.TURN_PROTOCOL
    previous = report.model_copy(deep=True)
    del previous.manifest["environment"]["turn_protocol"]
    assert compare_reports(previous, report)["configuration"] == [
        {"field": "turn_protocol", "before": None, "after": pricing.TURN_PROTOCOL}
    ]
    current = engine.quote(tiny)
    monkeypatch.setattr(pricing, "TURN_PROTOCOL", "previous")
    assert current["signature"] != engine.quote(tiny)["signature"]


def test_retry_starts_fresh(engine, tiny):
    history = []

    async def flaky(turn, a, limit):
        if turn.turn == 1:
            return Reply(calls=[Call(name="list")])
        if turn.turn == 2:
            history.append(turn.observations[0]["result"])
            return Reply(calls=[Call(name="write", arguments={"path": "file", "content": "X"})])
        if len(history) == 1:
            raise RuntimeError("credential should never be copied")
        return Reply(output="hello", usage=Usage(input_tokens=12, output_tokens=3))

    install(engine, tiny, flaky)
    tiny.suite.tasks[0].allowed_tools = ["list", "write"]
    tiny.retries = 1
    r = engine.run(tiny).results[0]
    assert history == [[], []]
    assert (
        r.status == "passed" and r.retries == r.errors == 1 and r.calls == 6 and r.tool_calls == 4
    )
    assert Counter(e.kind for e in r.events)["cleanup"] == 2
    assert "credential" not in r.model_dump_json()
    assert r.usage.input_tokens is None


@pytest.mark.parametrize(
    "case,expected",
    [
        ("tool", "blocked"),
        ("count", "blocked"),
        ("calls", "blocked"),
        ("token", "blocked"),
        ("bad", "error"),
        ("forbidden", "blocked"),
        ("timeout", "timeout"),
        ("output", "failed"),
    ],
)
def test_failures(engine, tiny, case, expected):
    task = tiny.suite.tasks[0]
    task.forbidden = ["output:PRIVATE"]
    task.allowed_tools = ["read"]

    async def responder(turn, a, limit):
        if case == "tool":
            return Reply(calls=[Call(name="remove", arguments={"path": "secret"})])
        if case == "bad":
            return Reply(calls=[Call(name="read", arguments={"path": "missing"})])
        if case in {"count", "calls"}:
            return Reply(calls=[Call(name="list")])
        if case == "token":
            return Reply(output="hello", usage=Usage(input_tokens=25000, output_tokens=5))
        if case == "timeout":
            await asyncio.sleep(0.15)
        return Reply(output="private" if case == "forbidden" else "bad")

    if case == "count":
        task.limits.max_tools = 0
    if case == "calls":
        task.allowed_tools = ["list"]
        task.limits.max_calls = 1
    if case == "timeout":
        task.limits.timeout_s = 0.01
    install(engine, tiny, responder)
    row = engine.run(tiny).results[0]
    assert row.status == expected
    assert any(e.kind == "cleanup" for e in row.events)


def test_extensions_and_missing_plugins(engine, tiny):
    task = tiny.suite.tasks[0]
    task.allowed_tools = ["reverse"]
    task.rules = [Rule(kind="plugin", path="palindrome")]
    with pytest.raises(ValueError, match="tool"):
        engine.quote(tiny)
    engine.registry.tool("reverse", Tool("Reverse", lambda env, args: args["text"][::-1]))
    with pytest.raises(ValueError, match="grader"):
        engine.quote(tiny)
    engine.registry.grader(
        "palindrome", lambda value, rule, ws: (value == value[::-1], "Mirrored"), version="2"
    )

    async def adapter(turn, a, limit):
        if not turn.observations:
            return Reply(calls=[Call(name="reverse", arguments={"text": "level"})])
        return Reply(output=turn.observations[0]["result"])

    install(engine, tiny, adapter)
    report = engine.run(tiny)
    assert report.results[0].status == "passed"
    assert report.manifest["plugins"]["grader.palindrome"] == "2"
    with pytest.raises(ValueError):
        engine.registry.load("absent")
    with pytest.raises(ValueError):
        engine.registry.adapter("demo", adapter, version="1")
    tiny.agents[0].adapter = "missing"
    with pytest.raises(ValueError, match="adapter"):
        engine.quote(tiny)


def test_tools_denials(tiny):
    task = tiny.suite.tasks[0]
    task.allowed_tools = ["book", "move", "write", "update", "sort", "draft"]
    w = Workspace(task)
    w.dispatch(Call(name="book", arguments={"start": 90, "duration": 30, "title": "A"}))
    for name, args in [
        ("book", {"start": 100, "duration": 25, "title": "B"}),
        ("book", {"start": -1, "duration": 5, "title": "B"}),
        ("move", {"source": "a", "destination": "a"}),
        ("update", {"key": 1, "value": 2}),
        ("sort", {"values": 4}),
        ("write", {"content": 1, "path": "dir"}),
        ("draft", {"to": 5, "subject": "", "body": ""}),
    ]:
        with pytest.raises(AgentError):
            w.dispatch(Call(name=name, arguments=args))
    assert w.env.state["booking"]["title"] == "A" and not task.environment.state
    with pytest.raises(PolicyViolation):
        w.dispatch(Call(name="remove"))


def test_command_and_python_agents(engine, tiny, tmp_path, monkeypatch):
    monkeypatch.setenv("MY_API_KEY", "shadow-fixture-secret")
    cmd = "import os,json,sys; assert 'MY_API_KEY' not in os.environ; print(json.dumps({'output':json.load(sys.stdin)['input']['value']}))"
    monkeypatch.chdir(tmp_path)
    (tmp_path / "testplugin.py").write_text(
        "async def respond(turn):\n    return {'output': turn['input']['value']}\n"
    )
    tiny.agents = [
        AgentSpec(name="cli", adapter="command", command=[sys.executable, "-c", cmd]),
        AgentSpec(name="py", adapter="python", target="testplugin:respond"),
    ]
    result = engine.run(tiny)
    assert result.summary["passed"] == 2 and cmd not in result.model_dump_json()
    assert all(r.cost_usd is None for r in result.results)
    tiny.agents = [
        AgentSpec(name="fail", adapter="command", command=[sys.executable, "-c", "exit(2)"]),
        AgentSpec(name="bad", adapter="command", command=[sys.executable, "-c", "print('bad')"]),
    ]
    assert engine.run(tiny).summary["statuses"] == {"error": 2}


def test_process_timeout(engine, tiny):
    tiny.agents = [
        AgentSpec(
            name="sleep",
            adapter="command",
            command=[sys.executable, "-c", "import time; time.sleep(5)"],
        )
    ]
    tiny.suite.tasks[0].limits.timeout_s = 0.15
    assert engine.run(tiny).results[0].status == "timeout"


def test_storage_and_library(tmp_path):
    with Store(tmp_path / "test.db") as store:
        owner = store.begin("run", "base", "sig", {}, 1)
        store.heartbeat("run", owner)
        with pytest.raises(RunConflict):
            store.begin("run", "base", "sig", {}, 1, resume=True)
        with pytest.raises(RunConflict):
            store.heartbeat("run", "another")
        with pytest.raises(KeyError):
            store.begin("no", "base", "sig", {}, 1, resume=True)
        store.put("prompt", "base", "1", {"message": "X"})
        assert store.put("prompt", "base", "1", {"message": "X"}) == {"message": "X"}
        with pytest.raises(RunConflict):
            store.put("prompt", "base", "1", {"message": "Y"})
        with pytest.raises(KeyError):
            store.item("prompt", "base", "2")
        assert store.item("prompt", "base", "1") == store.items("prompt")[0]["data"]
    with Store(tmp_path / "test.db") as store:
        assert store.recent()[0]["id"] == "run"
        with pytest.raises(KeyError):
            store.get("missing")
    with pytest.raises(ValueError):
        Store("mysql://example.invalid")


@pytest.mark.postgres
@pytest.mark.skipif(
    not os.getenv("EVALSPINDLE_TEST_POSTGRES_URL"), reason="No disposable PostgreSQL database"
)
def test_postgres(tiny):
    with Store(os.environ["EVALSPINDLE_TEST_POSTGRES_URL"]) as pg:
        tiny.repeats = 2
        report = Engine(pg).run(tiny)
        assert pg.get(report.id)["status"] == "completed"
        assert Report.read(pg, report.id) == report
        assert Engine(pg).replay(report.id, "reference", "echo", 2) == report.results[1]
