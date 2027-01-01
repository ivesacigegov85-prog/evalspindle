import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from evalspindle import Report
from evalspindle.cli import app, getting_started
from evalspindle.reports.export import write_reports

runner = CliRunner()


def invoke(*args, expected=0):
    result = runner.invoke(app, list(args))
    assert result.exit_code == expected, (result.output, result.exception)
    return result.output


def test_init_edit_verify_review(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = Path("my team/示例 项目")
    invoke("init", str(root))
    agent = (root / "alert_agent.py").resolve()
    original = agent.read_text(encoding="utf8")
    assert "Destination exists" in invoke("init", str(root), expected=2)
    assert agent.read_text(encoding="utf8") == original
    assert set(item.name for item in root.iterdir()) == {
        ".gitignore",
        "alert_agent.py",
        "README.md",
        "plan.yaml",
        "checks.yaml",
    }
    monkeypatch.chdir(root)
    assert "3 tasks" in invoke("validate", "checks.yaml")
    common = ("--db", ":memory:", "run", "-c", "plan.yaml", "--quiet")
    assert "66.7%" in invoke(*common, "-o", "artifacts/before", expected=1)
    base = "artifacts/before/report.json"
    report = Report.model_validate_json(Path(base).read_bytes())
    assert [r.task_id for r in report.results if r.status != "passed"] == ["boundary"]
    assert report.summary["cost_usd"] is None
    assert "gate failed" in invoke("verify", "artifacts/before")

    agent.write_text(original.replace("value >", "value >="), encoding="utf8")
    plan = Path("plan.yaml")
    plan.write_text(
        plan.read_text(encoding="utf8").replace("revision: '1'", "revision: '2'"), encoding="utf8"
    )
    assert "100.0%" in invoke(*common, "--baseline", base, "-o", "artifacts/after")
    assert "original baseline" in invoke("verify", "artifacts/after", expected=1)
    assert "gate passed" in invoke("verify", "artifacts/after", "--baseline", base)
    assert "reports 2" in invoke("review", "artifacts", "--check")
    newer = Report.model_validate_json(Path("artifacts/after/report.json").read_bytes())
    assert newer.comparisons[-1]["improvements"] == ["boundary"]
    assert {"field": "revision", "before": "1", "after": "2"} in newer.comparisons[-1][
        "configuration"
    ]
    assert not (tmp_path / "default.sqlite").exists()


def test_default_project_and_file_collision(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    invoke("init")
    assert (tmp_path / "agent-check" / "checks.yaml").is_file()
    Path("important").write_text("keep", encoding="utf-8")
    invoke("init", "important", expected=2)
    assert Path("important").read_text(encoding="utf-8") == "keep"


def test_offline_doctor_never_needs_secrets_or_assets(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALSPINDLE_DB", "postgresql://user:example-password@invalid/db")
    monkeypatch.setenv("OPENAI_API_KEY", "example-secret")
    monkeypatch.setattr(getting_started, "ASSETS", tmp_path)
    monkeypatch.setattr(getting_started, "find_spec", lambda _: None)
    data = invoke("doctor", "--json")
    assert "example-" not in data and "invalid" not in data
    checks = json.loads(data)
    assert checks["ok"] and checks["sqlite"] and checks["starter_tasks"] == 10
    assert not checks["studio_assets"] and not checks["web_packages"]
    assert not checks["postgres_driver"] and not checks["agents_sdk"]
    assert "Required checks failed" in invoke("doctor", "--studio", expected=1)
    assert "Ready" in invoke("doctor")
    assert not list(tmp_path.iterdir())


def test_doctor_requires_real_bundled_assets(tmp_path, monkeypatch):
    monkeypatch.setattr(getting_started, "ASSETS", tmp_path)
    monkeypatch.setattr(getting_started, "find_spec", lambda _: True)
    (tmp_path / "index.html").write_text(
        '<link href="/assets/main.css"><script src="/assets/main.js"></script>', encoding="utf8"
    )
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/main.css").write_text("body{}", encoding="utf8")
    assert not getting_started.studio_assets(tmp_path)
    (tmp_path / "assets/main.js").write_text("{}", encoding="utf8")
    assert "Ready" in invoke("doctor", "--studio")

    def missing(*args):
        raise FileNotFoundError

    def broken(*args):
        raise sqlite3.OperationalError

    monkeypatch.setattr(getting_started, "builtin", missing)
    monkeypatch.setattr(sqlite3, "connect", broken)
    checks = json.loads(invoke("doctor", "--json", expected=1))
    assert not checks["ok"] and not checks["sqlite"] and not checks["starter_tasks"]


def test_installed_archive_commands_are_temporary(tmp_path, engine, tiny, monkeypatch):
    import uvicorn

    folder = tmp_path / "set"
    report = engine.run(tiny)
    report.manifest["environment"]["engine"] = "1.0.0rc1"
    write_reports(report, folder)
    assert "Verified 1 trial and six files" in invoke("verify", str(folder))
    assert "reports 1" in invoke("review", str(folder), "--check")
    received = SimpleNamespace()

    def server(application, **kwargs):
        received.values = kwargs
        from fastapi.testclient import TestClient

        with TestClient(application) as client:
            assert not client.get("/api/health").json()["allow_models"]
            assert client.get(f"/api/runs/{report.id}").json() == report.model_dump(mode="json")

    monkeypatch.setattr(uvicorn, "run", server)
    monkeypatch.setenv("EVALSPINDLE_ALLOW_MODELS", "1")
    invoke("review", str(folder), "--port", "8989")
    assert received.values == {
        "host": "127.0.0.1",
        "port": 8989,
        "access_log": False,
        "proxy_headers": False,
    }
    (folder / "report.json").write_text("private-sentinel", encoding="utf-8")
    for command, code in [("verify", 1), ("review", 2)]:
        assert "private-sentinel" not in invoke(command, str(folder), expected=code)


@pytest.mark.parametrize("name", ["report.md", "report.csv"])
def test_incomplete_export_causes_failure(tmp_path, engine, tiny, name):
    write_reports(engine.run(tiny), tmp_path)
    (tmp_path / name).unlink()
    assert name in invoke("verify", str(tmp_path), expected=1)
