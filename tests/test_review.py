import sys

import pytest
from fastapi.testclient import TestClient

from evalspindle import AgentSpec, Engine, Plan, Report, builtin
from evalspindle.api.app import create_app
from evalspindle.reports.export import EXTENSIONS, write_reports
from scripts.check_report import InconsistentReport
from scripts.review_reports import ReviewStore, main


def test_ephemeral_archive_review(engine, tmp_path, monkeypatch):
    suite = builtin("extraction")
    prior = engine.run(Plan(suite=suite))
    matrix = Plan(
        suite=suite,
        agents=[AgentSpec.local("reference"), AgentSpec.local("quick")],
        repeats=2,
    )
    current = engine.run(matrix, baseline=prior)
    write_reports(prior, tmp_path / "baseline")
    write_reports(current, tmp_path / "decision")
    unrelated = tmp_path / "unrelated.sqlite"
    monkeypatch.setenv("EVALSPINDLE_DB", str(unrelated))
    with ReviewStore() as store:
        assert store.memory and store.load(tmp_path) == (2, 15)
        with pytest.raises(InconsistentReport, match="empty"):
            store.load(tmp_path)
        assert Report.read(store, current.id) == current
        for row in current.results:
            assert Engine(store).replay(current.id, row.agent, row.task_id, row.trial) == row
        with TestClient(create_app(store=store)) as web:
            assert web.get("/api/health").json()["allow_models"] is False
            assert len(web.get("/api/runs").json()) == 2
            for fmt, ext in EXTENSIONS.items():
                data = web.get(f"/api/runs/{current.id}/reports/{fmt}")
                assert data.status_code == 200
                assert data.content == (tmp_path / "decision" / f"report.{ext}").read_bytes()
            plan = Plan(
                suite=suite, agents=[AgentSpec(name="local", adapter="ollama", model="test")]
            )
            blocked = web.post("/api/runs", json={"plan": plan.model_dump(mode="json")})
            assert blocked.status_code == 403
            assert len(web.get("/api/runs").json()) == 2
    assert not unrelated.exists()


def test_review_separates_saved_exposure_from_session(engine, tiny, tmp_path):
    report = engine.run(tiny)
    # A fixture for a historical aggregate. There must be no new live ledger entries.
    report.exposure = {"held": 0.01, "settled": 0.02}
    write_reports(report, tmp_path)
    with ReviewStore() as store:
        assert store.load(tmp_path) == (1, 1)
        assert store.exposure() == {"held": 0, "settled": 0}
        assert Report.read(store, report.id).exposure == report.exposure


def test_review_rejects_incomplete_or_duplicate_input(engine, tiny, tmp_path):
    report = engine.run(tiny)
    with ReviewStore() as store:
        with pytest.raises(InconsistentReport, match="No exported"):
            store.load(tmp_path)
        write_reports(report, tmp_path / "one")
        csv = tmp_path / "one" / "report.csv"
        original = csv.read_bytes()
        csv.unlink()
        with pytest.raises(InconsistentReport, match="regular file"):
            store.load(tmp_path)
        csv.write_bytes(original + b"extra")
        with pytest.raises(InconsistentReport, match="report.csv"):
            store.load(tmp_path)
        csv.write_bytes(original)
        write_reports(report, tmp_path / "duplicate")
        with pytest.raises(InconsistentReport, match="Duplicate"):
            store.load(tmp_path)
        assert not store.recent()


def test_review_preflight_handles_errors_without_printing_data(
    engine, tiny, tmp_path, monkeypatch, capsys
):
    write_reports(engine.run(tiny), tmp_path)
    monkeypatch.setattr(sys, "argv", ["review", str(tmp_path), "--check"])
    main()
    assert "reports 1" in capsys.readouterr().out
    (tmp_path / "report.json").write_text("private-sentinel", encoding="utf-8")
    with pytest.raises(SystemExit) as failure:
        main()
    error = capsys.readouterr().err
    assert failure.value.code == 2 and "Cannot verify" in error
    assert "private-sentinel" not in error
