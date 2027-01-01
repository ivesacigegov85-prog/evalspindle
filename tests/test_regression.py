from threading import Event

import pytest

from evalspindle import AgentSpec, Gate, Plan, Report, builtin, compare_reports
from evalspindle.reports.export import render


def test_external_diff_survives_reload(engine):
    first = engine.run(Plan(suite=builtin("extraction")))
    candidate = Plan(
        suite=builtin("extraction"),
        agents=[AgentSpec(name="fast", model="quick", prompt_version="v2", prompt="Preserve case")],
        gate=Gate(min_success=0, max_drop=0),
    )
    later = engine.run(candidate, baseline=first)
    assert later == Report.read(engine.store, later.id)
    assert not later.gates["fast"]["passed"]
    assert later.comparisons == [compare_reports(first, later)]
    diff = later.comparisons[0]
    assert diff["before_id"] == first.id and diff["after_id"] == later.id
    assert diff["regressions"] == ["tag-scan"]
    assert {v["field"] for v in diff["configuration"]} == {"model", "prompt_version", "prompt_hash"}
    assert "Preserve case" not in str(diff["configuration"])
    assert "Settings changed" in render(later, "github")
    assert "Quality gates" in render(later, "html")
    assert "run_gates" in render(later, "csv")


def test_trace_points_to_first_failure_in_repeats(engine, tiny):
    tiny.repeats = 3
    before = engine.run(tiny)
    after = before.model_copy(deep=True)
    after.results[1].status = "failed"
    assert compare_reports(before, after)["tasks"][0]["trace_trial"] == 2
    assert compare_reports(before, before)["tasks"][0]["trace_trial"] == 1


def test_matrix_drop_limit_uses_first_agent_and_excludes_changed_tasks(engine):
    plan = Plan(
        suite=builtin("extraction"),
        agents=[AgentSpec.local(), AgentSpec.local("quick")],
        gate=Gate(min_success=0, max_drop=0.5),
    )
    r = engine.run(plan)
    assert r.gates["reference"]["passed"] and not r.gates["quick"]["passed"]
    assert "tag-scan" in r.gates["quick"]["failures"][0]
    plan.suite.tasks[0].description += " Updated."
    later = engine.run(plan, baseline=r)
    assert len(later.comparisons) == 3
    assert later.comparisons[-1]["changed"] == [plan.suite.tasks[0].id]
    assert later.comparisons[-1]["matched"] == 2
    assert later.gates["quick"]["passed"]
    assert "changed" in later.gates["quick"]["warnings"][0]


def test_external_pairing_fails_early_and_reports_plugin_versions(engine, tiny):
    base = engine.run(Plan(suite=tiny.suite, agents=[AgentSpec.local(), AgentSpec.local("quick")]))
    tiny.agents = [AgentSpec(name="third")]
    with pytest.raises(ValueError, match="Choose"):
        engine.run(tiny, baseline=base)
    with pytest.raises(ValueError, match="Provide"):
        engine.run(tiny, baseline_agent="quick")
    base.status = "paused"
    with pytest.raises(ValueError, match="completed"):
        engine.run(tiny, baseline=base)
    assert len(engine.store.recent()) == 1
    base.status = "completed"
    base.manifest["plugins"]["meter"] = "1.2"
    later = engine.run(tiny, baseline=base, baseline_agent="reference")
    changes = later.comparisons[0]["configuration"]
    assert changes == [{"field": "plugin.meter", "before": "1.2", "after": None}]


def test_baseline_is_pinned_until_resume(engine, tiny):
    control = engine.run(
        Plan(suite=tiny.suite, agents=[AgentSpec.local(), AgentSpec.local("quick")])
    )
    stop = Event()
    stop.set()
    interrupted = engine.run(tiny, baseline=control, stop=stop)
    assert interrupted.status == "paused"
    assert interrupted.manifest["baseline"]["pairs"] == {"reference": "reference"}
    changed = control.model_copy(deep=True)
    changed.results[0].status = "failed"
    for args in ({}, {"baseline": changed}, {"baseline": control, "baseline_agent": "quick"}):
        with pytest.raises(ValueError, match="same baseline"):
            engine.run(tiny, resume=interrupted.id, **args)
    restored = Report.model_validate_json(render(control, "json"))
    result = engine.run(tiny, baseline=restored, resume=interrupted.id)
    assert result.comparisons[0]["before_id"] == control.id
    assert result == Report.read(engine.store, result.id)


@pytest.mark.parametrize("defect", ["missing", "duplicate", "hash", "config", "future"])
def test_invalid_baseline_rejected_before_execution(engine, tiny, defect):
    tiny.repeats = 2
    control = engine.run(tiny)
    if defect == "missing":
        control.results.pop()
    if defect == "duplicate":
        control.results[1] = control.results[0]
    if defect == "hash":
        control.results[0].task_hash = "x"
    if defect == "config":
        del control.manifest["plan"]
    if defect == "future":
        control.format_version += 1
    with pytest.raises(ValueError, match="report|Report"):
        engine.run(tiny, baseline=control)
    assert len(engine.store.recent()) == 1
