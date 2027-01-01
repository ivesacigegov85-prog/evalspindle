"""Boundary cases for offline comparisons and consistency checks on exported evidence."""

from collections import Counter
from decimal import localcontext
from threading import Event

import pytest

from evalspindle import (
    AgentSpec,
    Call,
    Gate,
    Plan,
    Reply,
    Report,
    Scenario,
    Usage,
    analyze,
    builtin,
    compare,
    compare_reports,
)
from evalspindle.core.metrics import summarize
from evalspindle.core.safety import AgentError
from evalspindle.reports.archive import InconsistentReport, check_trials, load_archive, verify
from evalspindle.reports.decision import decision_markdown
from evalspindle.reports.export import write_reports
from evalspindle.reports.review import ReviewStore


@pytest.fixture
def two():
    source = builtin("extraction")
    return source.select([task.id for task in source.tasks[:2]])


def test_redistributing_the_same_totals_across_tasks_is_a_tie(engine, two):
    a = engine.run(Plan(suite=two, repeats=5))
    b = engine.run(Plan(suite=two, repeats=5))
    # Synthetic statuses and amounts isolate arithmetic. Both sides have three passes in
    # ten trials and cost USD 1.50. Averaging rounded task rates can declare a false win.
    for report, counts, costs in ((a, (0, 3), (0.1, 0.2)), (b, (1, 2), (0.15, 0.15))):
        for i, row in enumerate(report.results):
            row.status = "passed" if row.trial <= counts[i // 5] else "failed"
            row.cost_usd = costs[i // 5]
    item = analyze(a, b, gate=Gate(min_success=0), scenario=Scenario(monthly_trials=10))
    assert item.baseline.success == item.candidate.success == 0.3
    assert item.baseline.mean_usd == item.candidate.mean_usd == 0.15
    assert item.baseline.monthly_usd == item.candidate.monthly_usd == 1.5
    assert item.tradeoff == "equal" and item.delta == 0
    assert item.ties == 0 and len(item.regressions) == len(item.improvements) == 1
    assert analyze(b, a).tradeoff == "equal"
    diff = compare_reports(a, b)
    assert diff["success"] == {"before": 0.3, "after": 0.3, "delta": 0.0, "growth": 0.0}
    assert diff["cost_usd"] == {"before": 0.15, "after": 0.15, "delta": 0.0, "growth": 0.0}


def test_exact_limit_and_a_real_cost_increase_are_distinct(engine, two):
    a = engine.run(Plan(suite=two))
    b = engine.run(Plan(suite=two, repeats=2))
    a.results[0].cost_usd, a.results[1].cost_usd = 0.1, 0.2
    for row in b.results:
        row.cost_usd = 0.195
    gate = Gate(max_cost_growth=0.3, fail_on_warning=True)
    assert analyze(a, b, gate=gate).decision == "pass"
    assert compare_reports(a, b)["cost_usd"]["growth"] == 0.3
    b.results[-1].cost_usd += 0.000000001
    assert analyze(a, b, gate=gate).decision == "block"


def test_forecast_is_independent_of_callers_decimal_context(engine, two):
    a = engine.run(Plan(suite=two))
    b = engine.run(Plan(suite=two))
    b.results[0].cost_usd, b.results[1].cost_usd = 0.103, 0.203
    with localcontext() as ctx:
        ctx.prec = 2
        item = analyze(a, b, scenario=Scenario(monthly_trials=2, monthly_cap_usd=0.30))
    assert item.candidate.monthly_usd == 0.306 and item.candidate.within_cap is False
    assert item.decision == "block"


def test_only_selected_price_card_changes_are_disclosed_as_digests(engine, two):
    a = engine.run(Plan(suite=two, agents=[AgentSpec.local(), AgentSpec.local("quick")]))
    b = a.model_copy(deep=True)
    b.manifest["pricing"]["price_cards"][1]["price"]["source"] = "private-example"
    assert compare_reports(a, b, "reference", "reference")["configuration"] == []
    fields = compare_reports(a, b, "quick", "quick")["configuration"]
    assert [item["field"] for item in fields] == ["price_hash"]
    assert "private-example" not in str(fields)


def test_partial_reports_and_mixed_task_versions_do_not_enter_sdk_comparison(engine, tiny):
    stopped = Event()
    stopped.set()
    report = engine.run(tiny)
    incomplete = engine.run(tiny, stop=stopped)
    with pytest.raises(ValueError, match="completed"):
        compare_reports(incomplete, report)
    with pytest.raises(ValueError, match="completed"):
        compare_reports(report, incomplete)
    extra = report.results[0].model_copy(update={"task_hash": "changed", "trial": 2})
    with pytest.raises(ValueError, match="Multiple definitions"):
        compare(report.results, [*report.results, extra])


def test_unpaired_reservations_are_reviewed_only_for_the_selected_agent(engine, two):
    prior = engine.run(Plan(suite=two))
    current = engine.run(
        Plan(suite=builtin("extraction"), agents=[AgentSpec.local(), AgentSpec(name="other")])
    )
    extra = next(row for row in current.results if row.task_id not in prior.summary["tasks"])
    extra.held_usd, extra.cost_usd = 0.01, None
    scenario = Scenario(monthly_trials=100, monthly_cap_usd=0)
    decision = analyze(prior, current, candidate=extra.agent, scenario=scenario)
    assert decision.decision == "review" and decision.reasons == ["unsettled_spend"]
    assert decision.candidate.held_usd == 0 and decision.candidate.within_cap is True
    assert decision.added == [extra.task_id]
    assert "outside the matched" in decision_markdown(decision)
    assert analyze(prior, current, candidate="other", scenario=scenario).decision == "pass"


def test_trial_order_cannot_change_the_reference_or_first_failure(engine, two):
    a = engine.run(Plan(suite=two, repeats=3))
    b = engine.run(Plan(suite=two, repeats=3))
    for row in b.results[:2]:
        row.status = "failed"
        row.reason = f"repeat {row.trial}"
    expected = compare_reports(a, b)
    b.results.reverse()
    assert compare_reports(a, b) == expected
    assert expected["tasks"][0]["trace_trial"] == 1
    matrix = engine.run(Plan(suite=two, agents=[AgentSpec.local(), AgentSpec.local("quick")]))
    original = matrix.comparisons
    matrix.results.reverse()
    matrix.summary = summarize(matrix.results)
    matrix.assess([])
    assert matrix.comparisons == original


@pytest.mark.parametrize("version", ["1.0.0rc1", "1.0.0rc2"])
def test_prior_format_readers_stay_available(engine, tiny, tmp_path, version):
    report = engine.run(tiny)
    report.manifest["environment"]["engine"] = version
    write_reports(report, tmp_path)
    assert verify(tmp_path) == (1, True)
    assert load_archive(tmp_path / "report.json") == report


def test_saved_legacy_comparison_and_fresh_analysis_are_separate(engine, tiny, tmp_path):
    visits = Counter()
    counts = {"a": {"echo": 0, "second": 3}, "b": {"echo": 1, "second": 2}}

    async def fixture(turn, agent, limit):
        visits[agent.name, turn.task_id] += 1
        ok = visits[agent.name, turn.task_id] <= counts[agent.name][turn.task_id]
        return Reply(output=turn.input["value"] if ok else "miss")

    engine.registry.adapter("fixture", fixture, version="1")
    tiny.suite.tasks.append(tiny.suite.tasks[0].model_copy(update={"id": "second"}))
    tiny.agents = [AgentSpec(name=name, adapter="fixture") for name in counts]
    tiny.concurrency, tiny.repeats = 1, 5
    matrix = engine.run(tiny)
    assert matrix.comparisons[0]["success"]["delta"] == 0
    matrix.manifest["environment"]["engine"] = "1.0.0rc2"
    matrix.assess([])
    assert matrix.comparisons[0]["success"]["after"] == 0.30000000000000004
    write_reports(matrix, tmp_path)
    with ReviewStore() as session:
        assert session.load(tmp_path) == (1, 20)
        restored = Report.read(session, matrix.id)
        assert restored == matrix
        assert analyze(restored, restored, "a", "b").delta == 0


def test_trial_verification_is_read_only_and_does_not_need_a_pinned_baseline(engine, tiny):
    prior = engine.run(tiny)
    tiny.repeats = 2
    current = engine.run(tiny, baseline=prior)
    original = current.model_dump_json()
    assert check_trials(current) is None
    assert current.model_dump_json() == original
    current.summary["count"] += 1
    with pytest.raises(InconsistentReport, match="Summary"):
        check_trials(current)


@pytest.mark.parametrize("mode", ["retry", "blocked", "error", "unknown", "empty"])
def test_check_trials_accepts_incomplete_observations_from_real_attempts(engine, tiny, mode):
    attempts = 0

    async def fixture(turn, agent, limit):
        nonlocal attempts
        attempts += 1
        if mode == "empty":
            raise AgentError()
        if mode == "error" or (mode == "retry" and attempts == 1):
            raise RuntimeError("offline fixture")
        if mode == "blocked":
            return Reply(calls=[Call(name="list")])
        return Reply(output=turn.input["value"], usage=Usage(input_tokens=12, output_tokens=3))

    engine.registry.adapter("fixture", fixture, version="1")
    tiny.agents = [AgentSpec(name="local", adapter="fixture")]
    tiny.retries = 1
    report = engine.run(tiny)
    assert report.results[0].status == {
        "blocked": "blocked",
        "error": "error",
        "empty": "error",
    }.get(mode, "passed")
    assert report.results[0].cost_usd is None
    check_trials(report)


@pytest.mark.parametrize(
    "defect",
    [
        "check",
        "output",
        "terminal",
        "order",
        "hash",
        "completion",
        "negative",
        "tokens",
        "clock",
        "identity",
        "judge",
        "amount",
        "tools",
        "errors",
        "outcome",
    ],
)
def test_re_rendering_stale_trial_evidence_does_not_verify(engine, tiny, tmp_path, defect):
    report = engine.run(tiny)
    row = report.results[0]
    if defect == "check":
        row.checks[0].passed = False
        next(e for e in row.events if e.kind == "checks").data[0]["passed"] = False
    elif defect == "output":
        row.output = "stale"
    elif defect == "terminal":
        row.events[-1].data["status"] = "blocked"
    elif defect == "order":
        row.events[1].seq = row.events[0].seq
    elif defect == "hash":
        row.outcome_hash = ""
    elif defect == "completion":
        row.dimensions["completion"] = 0
    elif defect == "negative":
        row.cost_usd = -1
    elif defect == "tokens":
        row.usage.output_tokens = 100
    elif defect == "clock":
        row.events[1].ms = -10
    elif defect == "identity":
        row.category = "different"
    elif defect == "judge":
        row.judge = {"source": "llm", "score": 1.0}
    elif defect == "amount":
        next(e for e in row.events if e.kind == "usage").data["cost_usd"] = 0.01
    elif defect == "tools":
        row.tool_calls = 1
    elif defect == "errors":
        row.errors = 1
    else:
        row.outcome_hash = "0" * 64
    report.summary = summarize(report.results)
    write_reports(report, tmp_path)
    with pytest.raises(InconsistentReport):
        check_trials(report)
    with pytest.raises(InconsistentReport):
        verify(tmp_path)


@pytest.mark.parametrize("malformed", ["json", "pairs", "policy", "engine"])
def test_invalid_archives_use_safe_diagnostics(engine, tiny, tmp_path, malformed):
    report = engine.run(tiny)
    path = tmp_path / "report.json"
    if malformed == "json":
        path.write_text('{"private-example": "raw"}', encoding="utf8")
    else:
        if malformed == "pairs":
            report.manifest["baseline"] = {"pairs": ["private-example"]}
        if malformed == "policy":
            report.manifest["plan"]["weights"] = "private-example"
        if malformed == "engine":
            report.manifest["environment"]["engine"] = ["private-example"]
        write_reports(report, tmp_path)
    with pytest.raises(InconsistentReport) as error:
        verify(tmp_path)
    assert "private-example" not in str(error.value)
