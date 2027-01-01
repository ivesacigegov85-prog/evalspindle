import pytest

from evalspindle import AgentSpec, Plan, builtin
from evalspindle.core.metrics import total
from evalspindle.core.models import Check
from evalspindle.evaluators.checks import ratio, weighted
from evalspindle.reports.export import write_reports
from scripts.check_report import InconsistentReport, main, verify


def test_version_independent_float_and_integer_totals():
    # These decimal fractions expose a one-bit difference with naive addition.
    assert total([0.1, 0.2, 0.3]) == total([0.3, 0.2, 0.1]) == 0.6
    assert total([2**54, 1]) == 2**54 + 1
    assert total([0.0, None]) is None
    scores = {"completion": 0.1, "correctness": 0.2, "tools": 0.3}
    assert weighted(scores, {}) == 0.6 / 3
    checks = [
        Check(
            label="item",
            kind="equals",
            detail="observed",
            dimension="correctness",
            weight=w,
            passed=w == 0.3,
            required=False,
        )
        for w in scores.values()
    ]
    assert ratio(checks) == 0.5


def test_six_files_and_external_gate(engine, tmp_path, capsys):
    plan = Plan(suite=builtin("extraction"))
    prior = engine.run(plan)
    base = tmp_path / "base"
    write_reports(prior, base)
    assert verify(base) == (3, True)
    plan.agents = [AgentSpec.local("quick")]
    candidate = engine.run(plan, baseline=prior)
    write_reports(candidate, tmp_path)
    with pytest.raises(InconsistentReport, match="original baseline"):
        verify(tmp_path)
    with pytest.raises(InconsistentReport, match="differs"):
        verify(tmp_path, tmp_path / "report.json")
    with pytest.raises(InconsistentReport, match="no external"):
        verify(base, base / "report.json")
    original = base / "report.json"
    main([str(tmp_path), "--baseline", str(original)])
    assert "quality gate failed" in capsys.readouterr().out
    (tmp_path / "report.csv").write_text("stale", encoding="utf-8")
    with pytest.raises(InconsistentReport, match=r"report\.csv"):
        verify(tmp_path, original)


def test_recompute_decisions_and_scores(engine, tmp_path):
    report = engine.run(
        Plan(
            suite=builtin("tools"), agents=[AgentSpec.local(), AgentSpec.local("legacy")], repeats=2
        )
    )
    write_reports(report, tmp_path)
    assert verify(tmp_path)[0] == 12
    for field in ("score", "summary", "gate", "fingerprint", "version"):
        copy = report.model_copy(deep=True)
        if field == "score":
            copy.results[0].score = 0.123456
        elif field == "summary":
            copy.summary["passed"] = 123456
        elif field == "gate":
            copy.gates["reference"]["passed"] = False
        elif field == "fingerprint":
            copy.manifest["plan"]["suite"]["tasks"][0]["description"] += "changed"
        else:
            copy.manifest["environment"]["engine"] = "0.0.0"
        write_reports(copy, tmp_path)
        with pytest.raises(InconsistentReport):
            verify(tmp_path)


def test_check_errors_exclude_input(engine, tiny, tmp_path, capsys):
    write_reports(engine.run(tiny), tmp_path)
    main([str(tmp_path)])
    assert "Verified 1 trial and six files" in capsys.readouterr().out
    (tmp_path / "report.html").unlink()
    with pytest.raises(SystemExit) as failure:
        main([str(tmp_path)])
    assert failure.value.code == 1
    assert "report.html" in capsys.readouterr().err
    (tmp_path / "report.json").write_text('{"raw":"private-example"}', encoding="utf-8")
    with pytest.raises(SystemExit) as invalid:
        main([str(tmp_path)])
    assert invalid.value.code == 1
    assert "private-example" not in capsys.readouterr().err
