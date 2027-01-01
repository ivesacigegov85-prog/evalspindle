"""Repeatability must never turn a consistent error into a successful task."""

import json

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from evalspindle import (
    AgentSpec,
    Engine,
    Plan,
    Registry,
    RepeatPolicy,
    Reply,
    Rule,
    Store,
    diagnose_stability,
)
from evalspindle.api.app import create_app
from evalspindle.cli import app
from evalspindle.reports.reliability import stability_markdown
from examples.repeats import run_demo


def test_mixed_verdict_is_stable_across_storage_order(store):
    report = run_demo(store)
    diagnosis = diagnose_stability(report)
    assert diagnosis.decision == "block" and diagnosis.flaky == 1
    group = diagnosis.groups[0]
    assert (group.passed, group.trials, group.agreement) == (3, 4, 0.75)
    assert (group.first_pass, group.first_non_pass, group.first_different) == (1, 2, 2)
    assert group.statuses == {"passed": 3, "failed": 1}
    assert group.outcomes == 2
    report.results.reverse()
    assert diagnose_stability(report) == diagnosis
    assert report.results[0].trial == 4
    markdown = stability_markdown(diagnosis)
    assert "3/4" in markdown and "75.0%" in markdown and "BLOCK" in markdown
    assert "accepted batch" not in markdown
    assert "accepted batch" not in diagnosis.model_dump_json()
    assert diagnose_stability(report, policy=RepeatPolicy(max_flaky=1)).decision == "pass"
    assert diagnose_stability(report, policy=RepeatPolicy(min_repeats=5)).decision == "block"
    with pytest.raises(ValueError, match="absent"):
        diagnose_stability(report, "other")


def test_agreement_and_correctness_are_orthogonal(store, tiny):
    registry = Registry()
    values = iter(["hello red", "hello blue", "hello red"])

    async def answer(turn, agent, remaining):
        return Reply(output=next(values) if agent.name == "color" else "private-payload")

    registry.adapter("variant", answer, version="1")
    tiny.suite.tasks[0].rules = [Rule(kind="contains", value="hello")]
    report = Engine(store, registry).run(
        Plan(
            suite=tiny.suite,
            agents=[AgentSpec(name=n, adapter="variant") for n in ("color", "wrong")],
            repeats=3,
            concurrency=1,
        )
    )
    diagnosis = diagnose_stability(report)
    assert diagnosis.decision == "pass"
    assert (diagnosis.always_passed, diagnosis.never_passed, diagnosis.flaky) == (1, 1, 0)
    wrong, color = diagnosis.groups
    assert wrong.agent == "wrong" and wrong.agreement == 1 and wrong.first_pass is None
    assert not report.gates["wrong"]["passed"]
    assert color.agreement == 2 / 3 and color.first_different == 2
    assert color.passed == 3 and color.first_non_pass is None
    assert "private-payload" not in diagnosis.model_dump_json()
    assert "private-payload" not in stability_markdown(diagnosis)
    exact = RepeatPolicy(min_agreement=2 / 3)
    assert diagnose_stability(report, policy=exact).decision == "pass"
    strict = RepeatPolicy(min_agreement=0.67)
    assert diagnose_stability(report, "wrong", policy=strict).decision == "pass"
    assert diagnose_stability(report, policy=strict).below_agreement == 1
    assert diagnose_stability(report, "color", policy=strict).decision == "block"
    assert diagnose_stability(report, policy=RepeatPolicy(min_repeats=4)).decision == "review"


def test_single_observation_is_not_perfect_agreement(engine, tiny):
    report = engine.run(tiny)
    diagnosis = diagnose_stability(report)
    assert diagnosis.insufficient == 1 and diagnosis.decision == "review"
    assert diagnosis.groups[0].agreement is None and "N/A" in stability_markdown(diagnosis)
    report.status = "paused"
    with pytest.raises(ValueError, match="completed"):
        diagnose_stability(report)
    report.status = "completed"
    report.results.clear()
    with pytest.raises(ValueError, match="matrix"):
        diagnose_stability(report)


def test_api_matches_sdk_and_cli_without_reexecution(tmp_path):
    db = str(tmp_path / "stored.db")
    with Store(db) as store:
        report = run_demo(store)
        diagnosis = diagnose_stability(report)
        with TestClient(create_app(store=store, static_path=tmp_path)) as c:
            url = f"/api/runs/{report.id}/stability"
            response = c.get(url)
            assert response.status_code == 200
            assert response.json() == diagnosis.model_dump(mode="json")
            assert response.headers["Cache-Control"] == "no-store"
            assert c.get(url + "?agent=intermittent&max_flaky=1").json()["decision"] == "pass"
            assert c.get(url + "?max_flaky=1&min_agreement=1").json()["decision"] == "block"
            for invalid in ("agent=unknown", "max_flaky=-1", "min_agreement=1.1", "min_repeats=1"):
                assert c.get(url + "?" + invalid).status_code == 422
            assert c.get("/api/runs/missing/stability").status_code == 404
            assert len(store.recent(5)) == 1
    result = CliRunner().invoke(app, ["--db", db, "stability", report.id, "-f", "json"])
    assert result.exit_code == 0 and json.loads(result.stdout) == diagnosis.model_dump(mode="json")


def test_file_gate_is_read_only_validates_and_never_clobbers(store, tmp_path):
    runner = CliRunner()
    report = run_demo(store)
    path = tmp_path / "report.json"
    path.write_text(report.model_dump_json(), encoding="utf8")
    args = ["--db", "invalid://not-opened", "stability", str(path)]
    result = runner.invoke(app, [*args, "--enforce"])
    assert result.exit_code == 1 and "flaky" in result.stdout
    assert runner.invoke(app, [*args, "--enforce", "--max-flaky", "1"]).exit_code == 0
    output = tmp_path / "review" / "result.json"
    write = [*args, "-o", str(output), "-f", "json"]
    assert runner.invoke(app, write).exit_code == 0
    raw = output.read_bytes()
    assert json.loads(raw) == diagnose_stability(report).model_dump(mode="json")
    assert runner.invoke(app, write).exit_code == 2 and output.read_bytes() == raw
    assert runner.invoke(app, [*args, "--max-flaky", "-1"]).exit_code == 2
    report.results[0].output = "never-print-this"
    path.write_text(report.model_dump_json(), encoding="utf8")
    rejected = runner.invoke(app, args)
    assert rejected.exit_code == 2 and "never-print-this" not in rejected.output
    path.write_text("{broken:never-print-this", encoding="utf8")
    rejected = runner.invoke(app, args)
    assert rejected.exit_code == 2 and "never-print-this" not in rejected.output
