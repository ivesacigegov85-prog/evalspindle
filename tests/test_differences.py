from itertools import count

import pytest
from fastapi.testclient import TestClient

from evalspindle import AgentSpec, Engine, Plan, analyze, builtin, first_difference
from evalspindle.api.app import create_app
from evalspindle.core.models import Event
from evalspindle.reports.decision import decision_markdown


def stream(*steps):
    ids = count(1)
    return [
        Event(seq=next(ids), at="2027-01-01T00:00:00Z", ms=1.0, attempt=1, kind=kind, data=data)
        for kind, data in steps
    ]


def test_ignore_clocks_and_accounting_keep_action_kind_order_and_json_type(engine, tiny):
    row = engine.run(tiny).results[0]
    first = row.model_copy(deep=True)
    first.events = stream(
        ("input", "prompt A"), ("usage", 12), ("tool_call", {"a": 1, "b": 2}), ("output", True)
    )
    second = row.model_copy(deep=True)
    second.events = stream(("init", {}), ("tool_call", {"b": 2, "a": 1}), ("output", True))
    second.events[1].ms = 320
    assert first_difference(first, second) is None
    second.events[-1].data = 1
    at = first_difference(first, second)
    assert at.position == 2 and at.baseline.seq == 4 and at.candidate.seq == 3
    assert at.candidate.kind == "output"
    second.events[1].kind = "tool_result"
    assert first_difference(first, second).position == 1
    second.events = []
    missing = first_difference(first, second)
    assert missing.position == 1 and missing.candidate is None
    assert first_difference(second, first).baseline is None
    second.task_hash = "changed"
    with pytest.raises(ValueError, match="same task"):
        first_difference(first, second)


def test_comparison_pointers_open_original_public_events(store, tmp_path):
    matrix = Engine(store).run(
        Plan(
            suite=builtin("extraction"),
            agents=[AgentSpec.local(), AgentSpec.local("quick")],
            repeats=3,
        )
    )
    analysis = analyze(matrix, matrix, "reference", "quick")
    (loss,) = analysis.regressions
    assert loss.task_id == "tag-scan" and loss.baseline_trial == loss.trial == 1
    assert loss.difference.baseline.kind == loss.difference.candidate.kind == "output"
    assert "First difference" in decision_markdown(analysis)
    with TestClient(create_app(store=store, static_path=tmp_path)) as client:
        selected = {
            "before": matrix.id,
            "after": matrix.id,
            "base": "reference",
            "candidate": "quick",
        }
        details = client.post("/api/compare", json=selected).json()["losses"]
        assert details == [loss.model_dump(mode="json")]
        values = []
        for name, point in (
            ("reference", loss.difference.baseline),
            ("quick", loss.difference.candidate),
        ):
            path = f"/api/runs/{matrix.id}/trials/{name}/tag-scan/1"
            event = client.get(path).json()["events"][point.seq - 1]
            assert event["kind"] == point.kind
            values.append(event["data"])
        assert values[0] != values[1]
    assert len(store.recent()) == 1


def test_representative_repeats_are_chosen_by_outcome_not_storage_order(engine):
    suite = builtin("extraction").select(["tag-scan"])
    a = engine.run(Plan(suite=suite, repeats=3))
    b = engine.run(Plan(suite=suite, repeats=4, agents=[AgentSpec.local("quick")]))
    a.results[0].status = "failed"
    b.results[0].status = "passed"
    a.results.reverse()
    b.results.reverse()
    (loss,) = analyze(a, b).regressions
    assert loss.baseline_trial == 2 and loss.trial == 2
    for result in [*a.results, *b.results]:
        result.events = []
    cleared = analyze(a, b)
    assert cleared.regressions[0].difference is None
    assert "No observed difference" in decision_markdown(cleared)
    a.results[1].events = stream(("error", "private-example"))
    brief = decision_markdown(analyze(a, b))
    assert "end" in brief and "private-example" not in brief
