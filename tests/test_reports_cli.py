import csv
import io
import json
import xml.etree.ElementTree as ET

import pytest
from sqlalchemy.exc import SQLAlchemyError
from typer.testing import CliRunner

from evalspindle import AgentSpec, Gate, Plan, Report, builtin, check_gate, compare
from evalspindle.cli import app
from evalspindle.reports.export import EXTENSIONS, money, render, write_reports

runner = CliRunner()


def test_database_error_does_not_echo_parameters(monkeypatch):
    def unavailable(*args):
        raise SQLAlchemyError("sensitive-driver-diagnostics")

    monkeypatch.setattr("evalspindle.cli.commands.Store", unavailable)
    error = call("history", code=2)
    assert "Database operation failed" in error.output
    assert "sensitive-driver-diagnostics" not in error.output


def call(*args, code=0):
    r = runner.invoke(app, list(map(str, args)))
    assert r.exit_code == code, (r.output, repr(r.exception))
    return r


def test_exports_and_determinism(engine, tmp_path):
    plan = Plan(suite=builtin("extraction"), agents=[AgentSpec.local(), AgentSpec.local("legacy")])
    report = engine.run(plan)
    paths = write_reports(report, tmp_path)
    assert len(paths) == len(EXTENSIONS) == 6
    restored = Report.model_validate_json((tmp_path / "report.json").read_bytes())
    assert restored == report
    for fmt, suffix in EXTENSIONS.items():
        expected = render(report, fmt)
        data = (tmp_path / ("report." + suffix)).read_bytes()
        assert expected.encode() == data == render(restored, fmt).encode()
        assert report.id in expected
    csv_data = list(csv.DictReader(io.StringIO(render(report, "csv"))))
    assert len(csv_data) == 6 and csv_data[0]["input_tokens"] == "N/A"
    assert "unknown" not in csv_data[0]["run_environment"]
    xml = ET.fromstring(render(report, "junit"))
    assert len(xml.findall("testcase")) == 6
    assert len(xml.findall("testcase/failure")) == 1
    assert "Recorded timeline" in render(report, "html")
    assert "Regressions" in render(report, "github")
    assert "legacy" in render(report, "markdown")
    assert money(0.000125) == "$0.000125"
    with pytest.raises(ValueError):
        render(report, "text")


def test_export_escaping(engine, tiny):
    tiny.suite.tasks[0].name = "=1+2 | <script>bad()</script>"
    tiny.label = "<img src=x onerror=alert(1)> @here"
    r = engine.run(tiny)
    assert "<script>" not in render(r, "html") and "<img " not in render(r, "html")
    assert "@here" not in render(r, "github")
    assert list(csv.DictReader(io.StringIO(render(r, "csv"))))[0]["task_name"].startswith("'=")
    r.results[0].judge = {"source": "llm", "score": 0.3}
    r.results[0].status = "error"
    r.results[0].reason = "\0bad"
    assert ET.fromstring(render(r, "junit")).find("testcase/error") is not None
    assert "Subjective" in render(r, "html") and "Subjective" in render(r, "markdown")


def test_cost_gate(engine, tiny):
    report = engine.run(tiny)
    before = report.results
    after = report.model_copy(deep=True).results
    after[0].cost_usd = 2
    before[0].cost_usd = 1
    after[0].elapsed_ms = before[0].elapsed_ms * 2
    diff = compare(before, after)
    g = check_gate(report.summary, Gate(max_time_growth=0.5), diff)
    assert g["passed"] and len(g["warnings"]) == 2
    assert not check_gate(report.summary, Gate(fail_on_warning=True), diff)["passed"]
    before[0].cost_usd = 0
    assert "from zero" in check_gate(report.summary, Gate(), compare(before, after))["warnings"][0]
    after[0].cost_usd = None
    assert (
        "unavailable" in check_gate(report.summary, Gate(), compare(before, after))["warnings"][0]
    )
    assert not check_gate({"cost_usd": None, "success": 1}, Gate(require_cost=True))["passed"]
    assert not check_gate(report.summary, Gate(max_drop=0.1))["passed"]


def test_cli_complete(tmp_path, monkeypatch):
    assert "rc" in call("--version").output
    assert "starter" in call("benchmarks").output
    path = tmp_path / "tasks.yaml"
    call("validate", "tag-scan", "-o", path)
    call("validate", path, "-o", tmp_path / "tasks.json")
    assert "Valid" in call("validate", tmp_path / "tasks.json").output
    out = tmp_path / "out"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    first = call("run", path, "-o", out, "--github-summary", "--repeats", 2, "--concurrency", 1)
    assert "[2/2]" in first.output
    report = Report.model_validate_json((out / "report.json").read_bytes())
    assert report.id in (tmp_path / "summary").read_text(encoding="utf8")
    assert report.id in call("history").output
    assert "Recorded events" in call("replay", report.id, "tag-scan").output
    call("export", report.id, "-o", tmp_path / "copy", "-f", "json")
    assert (tmp_path / "copy/report.json").read_bytes() == (out / "report.json").read_bytes()
    call(
        "run",
        "core",
        "--task",
        "tag-scan",
        "-a",
        "quick",
        "--quiet",
        "--baseline",
        report.id,
        "--max-drop",
        "0",
        "-o",
        tmp_path / "second",
        code=1,
    )
    compared = call(
        "compare",
        report.id,
        tmp_path / "second/report.json",
        "--min-success",
        "0",
        "--max-drop",
        "0",
        code=1,
    )
    assert "regressions" in compared.output
    call("compare", tmp_path / "second/report.json", report.id)
    call("export", out / "report.json", "-o", tmp_path / "recreated", "-f", "markdown")
    assert (tmp_path / "recreated/report.md").exists()
    call("schedule", "--suite", "tag-scan", "--every", "0.001", "--count", 2)
    call(
        "schedule",
        "--suite",
        "tag-scan",
        "--every",
        "0.001",
        "--count",
        1,
        "--agent",
        "quick",
        code=1,
    )
    call("schedule", "--agent", "openai:gpt-6-luna", code=2)
    call("schedule", "--count", 0, code=2)


def test_cli_safety_and_config(tmp_path):
    call("validate", "bad-pack", code=2)
    call("run", "starter", "--task", "missing", code=2)
    call("run", "--github-summary", code=2)
    call("run", "--min-success", "1.1", code=2)
    call("run", "--agent", "missing", code=2)
    preview = call("run", "tag-scan", "-a", "openai:gpt-6-luna", "--quote")
    assert json.loads(preview.stdout)["approval"]
    call("run", "tag-scan", "-a", "openai:gpt-6-luna", code=2)
    f = tmp_path / "config.yaml"
    f.write_text("suite: tag-scan\nagents:\n  - {name: one, model: quick}\ngate: {min_success: 0}")
    call("run", "--config", f)
    f.write_text("[]")
    call("run", "--config", f, code=2)
    f.write_text(json.dumps({"suite": builtin("tag-scan").model_dump()}))
    call("run", "--config", f)
