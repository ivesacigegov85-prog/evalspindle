import json
from pathlib import Path

import pytest

from evalspindle import Engine, Registry, builtin, load_suite
from evalspindle.cli.config import resolve_plan
from evalspindle.evaluators.arithmetic import calculate
from examples.extension.fruit_plugin import register, unordered
from marketplace.templates.triage import render
from scripts.check_catalog import verify

ROOT = Path(__file__).resolve().parents[1]


def example(name):
    return resolve_plan(None, ROOT / "examples" / (name + ".yaml"), None, None, {}, {}, {})


def test_repository_catalog_and_plugin(store):
    index = verify()
    assert {e.kind for e in index.entries} == {
        "suite",
        "task",
        "dataset",
        "adapter",
        "grader",
        "tool",
        "template",
    }
    registry = Registry()
    register(registry)
    engine = Engine(store, registry)
    plan = example("extension")
    dataset = json.loads((ROOT / "marketplace/datasets/labels.json").read_text("utf-8"))
    for case in dataset:
        task = plan.suite.tasks[0]
        task.expected = case.pop("expected")
        task.input = case
        task.rules[1].value = len(case["labels"])
        result = engine.run(plan)
        assert result.summary["passed"] == 2
        assert result.manifest["plugins"]["adapter.fruit-counter"] == "0.1.0"
        assert result.results[0].snapshot["state"]["entries"] == len(case["labels"])
        assert "Passed 2 / 2" in render(result)
        assert not unordered(["unknown"], None, type("Fixture", (), {"task": task}))[0]


@pytest.mark.parametrize("name", ["command", "python", "prompts"])
def test_offline_examples(name, engine, monkeypatch):
    monkeypatch.chdir(ROOT)
    report = engine.run(example(name))
    if name == "prompts":
        assert report.comparisons[0]["improvements"] == ["tag-scan"]
        assert "original/tag-scan" in render(report)
    else:
        assert report.summary["success"] == 1 and report.results[0].output == 42


@pytest.mark.parametrize(
    "name", ["providers", "judge", "ollama", "compatible", "local-matrix", "llama-cpp"]
)
def test_quote_only(name, engine):
    preview = engine.quote(example(name))
    assert preview["requires_approval"] and len(preview["approval"]) == 16
    assert not engine.store.recent()


def test_protocol_smoke_requires_review(monkeypatch, capsys):
    import sys

    from scripts import check_local_protocols as script

    monkeypatch.setattr(script, "version", lambda key: "fixture")
    monkeypatch.setattr(script, "guarded_check", lambda: pytest.fail("Unexpected inference"))
    monkeypatch.setattr(sys, "argv", ["check", "--quote"])
    assert script.main() == 0
    preview = capsys.readouterr().out
    assert script.ROOT in preview and '"api_usd": 0' in preview
    monkeypatch.setattr(sys, "argv", ["check", "--approve", "stale"])
    with pytest.raises(SystemExit) as error:
        script.main()
    assert error.value.code == 2
    script.local_only("socket.connect", (None, script.ADDRESS))
    with pytest.raises(RuntimeError):
        script.local_only("socket.connect", (None, ("127.0.0.1", 2)))
    with pytest.raises(RuntimeError):
        script.local_only("socket.getaddrinfo", ("example.invalid", 443))


async def test_protocol_smoke_uses_local_origin():
    import httpx

    from scripts import check_local_protocols as script

    def handle(req):
        assert str(req.url) == script.ROOT + "/v1/messages"
        return httpx.Response(
            200, json={"content": [{"type": "text", "text": '{"final":"indigo"}'}]}
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        requests = []
        reply = await script.run_one("anthropic", "/v1/messages", client, requests)
    assert reply.output == "indigo" and requests == ["/v1/messages"]


def test_each_local_definition():
    for f in ("total.yaml", "meter.json"):
        task = load_suite(ROOT / "examples" / f).tasks[0]
        assert task.expected == 42
        assert task.id not in {t.id for t in builtin().tasks}


def test_unit_arguments_are_bound_by_name_in_any_serialization():
    assert calculate("def solve(y, x): return x - y", {"x": 7, "y": 3}) == 4
    with pytest.raises(ValueError):
        calculate("def solve(y, z): return y - z", {"x": 7, "y": 3})
