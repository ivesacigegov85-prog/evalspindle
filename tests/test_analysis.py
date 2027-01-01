"""Negative controls and contract tests for calculated evidence, with zero network traffic."""

import json
import random

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from typer.testing import CliRunner

from evalspindle import AgentSpec, Gate, Plan, Scenario, analyze, builtin
from evalspindle.api.app import create_app
from evalspindle.cli import app
from evalspindle.core.analysis import task_interval
from evalspindle.reports.decision import decision_markdown
from evalspindle.reports.export import write_reports


def test_resampling_known_case_and_local_random_state():
    state = random.getstate()
    assert task_interval([0.0] * 7) is None
    tied = task_interval([0.125] * 8)
    assert tied is not None and tied.lower == tied.upper == 0.125
    # An equal mix of losses and ties gives a Binomial(8, 0.5) loss count.
    # Its central 95% endpoints are 1 and 7 losses out of 8.
    deltas = [-1.0] * 4 + [0.0] * 4
    actual = task_interval(deltas)
    assert actual is not None
    assert (actual.lower, actual.upper) == (-0.875, -0.125)
    assert task_interval(deltas) == actual
    assert random.getstate() == state


@pytest.fixture
def reports(engine):
    suite = builtin("starter")
    first = engine.run(Plan(suite=suite))
    second = engine.run(Plan(suite=suite, agents=[AgentSpec.local("quick")], repeats=2))
    return first, second


def test_paired_diagnostics_preserve_evidence_and_use_equal_task_weights(reports):
    a, b = reports
    original = b.model_dump_json()
    item = analyze(a, b, gate=Gate(max_drop=0))
    assert b.model_dump_json() == original
    assert item.matched == 10
    assert item.coverage == 1
    assert item.baseline.trials == 10 and item.candidate.trials == 20
    assert item.baseline.agreement is None and item.candidate.agreement == 1
    assert item.decision == "block" and "quality_gate" in item.reasons
    assert item.tradeoff == "baseline"
    assert item.improvements == [] and item.regressions
    assert item.ties + len(item.regressions) == item.matched
    assert "repeats" in item.changed_settings
    assert item.interval.lower <= item.delta <= item.interval.upper
    assert "## Regressions" in decision_markdown(item)
    b.results.reverse()
    assert item == analyze(a, b, gate=Gate(max_drop=0))
    reverse = analyze(b, a)
    assert reverse.decision == "pass" and reverse.tradeoff == "candidate"
    assert reverse.delta == -item.delta
    assert sorted(reverse.improvements) == sorted(r.task_id for r in item.regressions)


def test_incomplete_or_changed_tasks_cannot_disappear_into_a_green_decision(engine):
    first = builtin("extraction")
    other = first.model_copy(deep=True)
    other.tasks[1].version = "2"
    other.tasks[2] = builtin("tools").tasks[0]
    a = engine.run(Plan(suite=first))
    b = engine.run(Plan(suite=other))
    item = analyze(a, b)
    assert item.changed == [first.tasks[1].id]
    assert item.removed == [first.tasks[2].id]
    assert item.added == [other.tasks[2].id]
    assert item.gate["passed"] and item.decision == "review"
    assert item.reasons == ["incomplete_baseline"]
    assert item.coverage == 1 / 3 and item.matched == 1
    assert item.interval is None
    assert "Changed tasks" in decision_markdown(item)
    assert analyze(a, b, scenario=Scenario(require_continuity=False)).decision == "pass"
    unchanged = analyze(a, a)
    assert unchanged.reasons == ["same_selection"] and unchanged.tradeoff == "equal"
    c = engine.run(Plan(suite=builtin("tools")))
    empty = analyze(a, c, scenario=Scenario(monthly_trials=1))
    assert empty.decision == "block" and not empty.matched
    assert empty.delta is None and empty.coverage == 0 and empty.tradeoff == "unknown"
    assert empty.baseline.monthly_usd is None and empty.candidate.success is None
    c.completed -= 1
    with pytest.raises(ValueError, match="completed"):
        analyze(a, c)


def test_hypothetical_budget_unknown_cost_and_holds(reports):
    a, b = reports
    plan = Scenario(monthly_trials=100, monthly_cap_usd=0)
    free = analyze(b, a, scenario=plan)
    assert free.candidate.monthly_usd == 0 and free.candidate.within_cap
    assert "Monthly cap" in decision_markdown(free)
    # Synthetic amounts exercise the arithmetic only. No pricing provider is invoked.
    for row in a.results:
        row.cost_usd = 0.01
    paid = analyze(b, a, scenario=plan)
    assert paid.candidate.monthly_usd == 1 and not paid.candidate.within_cap
    assert paid.tradeoff == "tradeoff" and paid.decision == "block"
    assert paid.reasons == ["monthly_cap"]
    assert analyze(
        b, a, scenario=Scenario(monthly_trials=100, monthly_cap_usd=1)
    ).candidate.within_cap
    a.results[1].cost_usd = None
    a.results[1].held_usd = 0.01
    uncertain = analyze(b, a, scenario=plan)
    assert uncertain.decision == "review"
    assert uncertain.reasons == ["unknown_spend", "unsettled_spend"]
    assert uncertain.candidate.monthly_usd is None and uncertain.candidate.within_cap is None
    assert uncertain.candidate.unknown_costs == 1 and uncertain.tradeoff == "unknown"
    assert analyze(b, a, gate=Gate(require_cost=True)).decision == "block"


def test_exact_cent_boundaries(engine):
    source = builtin("tools")
    suite = source.select([task.id for task in source.tasks[:2]])
    a = engine.run(Plan(suite=suite))
    b = engine.run(Plan(suite=suite))
    b.results[0].cost_usd, b.results[1].cost_usd = 0.1, 0.2
    scenario = Scenario(monthly_trials=2, monthly_cap_usd=0.3)
    item = analyze(a, b, scenario=scenario)
    assert item.candidate.monthly_usd == 0.3 and item.candidate.within_cap is True
    assert item.tradeoff == "baseline"
    b.results[1].cost_usd = 0.200000001
    assert not analyze(a, b, scenario=scenario).candidate.within_cap


@pytest.mark.parametrize(
    "options",
    [
        {"monthly_cap_usd": 0},
        {"monthly_trials": 0},
        {"monthly_trials": 1.25},
        {"monthly_trials": True},
        {"monthly_trials": 1_000_000_001},
        {"monthly_trials": 1, "monthly_cap_usd": -1},
        {"monthly_trials": 2, "monthly_cap_usd": float("nan")},
    ],
)
def test_invalid_scenarios(options):
    with pytest.raises(ValidationError):
        Scenario(**options)


def test_decision_brief_omits_conversation_and_free_text(reports):
    a, b = reports
    for row in b.results:
        row.reason = "secret-free-text"
        row.output = "secret-free-text"
        for check in row.checks:
            check.label = check.detail = "secret-free-text"
    item = analyze(a, b)
    assert "secret-free-text" not in item.model_dump_json() + decision_markdown(item)


def test_same_numbers_in_sdk_api_and_cli(tmp_path, engine, store, monkeypatch):
    matrix = engine.run(
        Plan(suite=builtin("extraction"), agents=[AgentSpec.local(), AgentSpec.local("quick")])
    )
    kwargs = {"base": "reference", "candidate": "quick"}
    scenario = Scenario(monthly_trials=100, monthly_cap_usd=1)
    gate = Gate(max_drop=0)
    item = analyze(matrix, matrix, **kwargs, gate=gate, scenario=scenario)
    assert item.regressions[0].trial == 1 and item.regressions[0].failed_kinds
    request = {
        "before": matrix.id,
        "after": matrix.id,
        **kwargs,
        "gate": gate.model_dump(),
        "scenario": scenario.model_dump(),
    }
    with TestClient(create_app(store=store, static_path=tmp_path)) as web:
        assert web.post("/api/analysis", json=request).json() == item.model_dump(mode="json")
        brief = web.post("/api/analysis?fmt=markdown", json=request)
        assert brief.status_code == 200 and brief.text == decision_markdown(item)
        assert "attachment" in brief.headers["content-disposition"]
        assert web.post("/api/analysis", json={**request, "base": "absent"}).status_code == 422
        assert (
            web.post(
                "/api/analysis", json={**request, "scenario": {"monthly_trials": 0}}
            ).status_code
            == 422
        )
        assert web.post("/api/analysis", json={**request, "after": "missing"}).status_code == 404
    write_reports(matrix, tmp_path)
    path = str(tmp_path / "report.json")
    monkeypatch.setenv("EVALSPINDLE_DB", "bad-dsn")
    args = [
        "analyze",
        path,
        path,
        "--base",
        "reference",
        "--candidate",
        "quick",
        "--monthly-trials",
        "100",
        "--monthly-cap-usd",
        "1",
        "--max-drop",
        "0",
    ]
    runner = CliRunner()
    data = runner.invoke(app, [*args, "--format", "json", "--enforce"])
    assert data.exit_code == 1
    assert json.loads(data.output) == item.model_dump(mode="json")
    target = tmp_path / "release" / "decision.md"
    file_args = [*args, "-o", str(target)]
    saved = runner.invoke(app, file_args)
    assert saved.exit_code == 0
    assert target.read_text(encoding="utf8") == brief.text
    assert runner.invoke(app, file_args).exit_code == 2
    assert target.read_text(encoding="utf8") == brief.text
