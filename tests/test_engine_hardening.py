"""Offline regression cases for interrupted and unsuccessful metered calls."""

import sys
import threading
from datetime import date

import httpx
import pytest

from evalspindle import AgentSpec, Call, Engine, Price, Registry, Reply, Store, Usage
from evalspindle.adapters.providers import Provider
from evalspindle.core.safety import PolicyViolation, Redactor
from evalspindle.storage.database import RunConflict

CARD = Price(
    input=2, output=5, cached=1, write=4, source="Synthetic test rates", as_of=date(2026, 1, 1)
)


def metered(engine, tiny):
    calls = []

    async def answer(turn, spec, limit):
        calls.append(turn.task_id)
        return Reply(output="hello", usage=Usage(input_tokens=10, output_tokens=2))

    engine.registry.adapter("fixture", answer, version="1")
    tiny.agents = [AgentSpec(name="custom", adapter="fixture", price=CARD)]
    tiny.concurrency = 1
    tiny.repeats = 2
    return calls


@pytest.mark.parametrize("settled", [True, False])
def test_resume_checks_all_spend_before_acquiring_lease(tmp_path, tiny, settled):
    path = tmp_path / "interrupted.db"
    with Store(path) as previous, Store(path) as current:
        engine = Engine(current)
        calls = metered(engine, tiny)
        preview = engine.quote(tiny)
        manifest = engine.manifest(tiny, preview, Redactor())
        args = ("job", "Mini", preview["signature"], manifest, tiny.total)
        owner = previous.begin(*args)
        # Worker two reached the provider while worker one had no result yet.
        hold = previous.reserve("job", owner, "custom:echo:2", 50, 100, 100, 100)
        if settled:
            previous.settle(hold, 30)
        previous.finish("job", owner, "paused", {}, "Interrupted before checkpoint")
        before = previous.get("job")
        exposure = previous.exposure(run_id="job")
        reason = "settled charges" if settled else "hold"
        with pytest.raises(PolicyViolation, match=reason):
            engine.run(tiny, resume="job")
        with pytest.raises(PolicyViolation, match=reason):
            current.begin(*args, resume=True)
        assert calls == []
        assert current.get("job") == before
        assert current.exposure(run_id="job") == exposure
        assert current.done("job") == set()


def test_resume_skips_checkpointed_charges(engine, tiny):
    calls = metered(engine, tiny)
    stop = threading.Event()
    partial = engine.run(tiny, progress=lambda _: stop.set(), stop=stop)
    assert partial.status == "paused" and len(calls) == 1
    report = engine.run(tiny, resume=partial.id)
    assert report.status == "completed" and len(calls) == 2
    assert report.exposure == {"settled": 0.00006, "held": 0}
    assert report.summary["cost_usd"] == report.exposure["settled"]


def mocked_provider(tiny, store, monkeypatch, kind, body):
    seen = []

    def handle(req):
        seen.append(req.url.path)
        return httpx.Response(200, json=body)

    monkeypatch.setenv("FIXTURE_KEY", "offline-fixture")
    tiny.agents = [
        AgentSpec(
            name="fixture",
            adapter=kind,
            key_env="FIXTURE_KEY",
            price=CARD,
            endpoint="https://example.invalid/v1" if kind == "compatible" else None,
        )
    ]
    engine = Engine(store, Registry(Provider(httpx.MockTransport(handle))))
    report = engine.run(tiny, approval=engine.quote(tiny)["approval"])
    assert len(seen) == 1
    return report


@pytest.mark.parametrize(
    "kind,body,cost",
    [
        ("openai", {"output": None, "usage": {"input_tokens": 10, "output_tokens": 2}}, 30),
        (
            "anthropic",
            {"usage": {"input_tokens": 8, "cache_read_input_tokens": 2, "output_tokens": 2}},
            28,
        ),
        (
            "gemini",
            {"candidates": [], "usageMetadata": {"promptTokenCount": 10, "totalTokenCount": 12}},
            30,
        ),
        (
            "compatible",
            {"choices": [], "usage": {"prompt_tokens": 10, "completion_tokens": 2}},
            30,
        ),
        ("ollama", {"prompt_eval_count": 10, "eval_count": 2}, 0),
    ],
)
def test_no_candidate_preserves_reported_usage(tiny, store, monkeypatch, kind, body, cost):
    body["diagnostic"] = "do not store this"
    report = mocked_provider(tiny, store, monkeypatch, kind, body)
    row = report.results[0]
    assert row.status == "error" and row.output is None
    assert (row.usage.input_tokens, row.usage.output_tokens) == (10, 2)
    assert row.cost_usd == cost / 1_000_000
    assert report.exposure == {"settled": row.cost_usd, "held": 0}
    assert not any(event.kind in {"output", "tool_call"} for event in row.events)
    assert "do not store this" not in report.model_dump_json()


def test_no_candidate_and_partial_usage_retains_hold_and_stops(tiny, store, monkeypatch):
    tiny.retries = 2
    body = {"candidates": [], "usageMetadata": {"promptTokenCount": 10}}
    report = mocked_provider(tiny, store, monkeypatch, "gemini", body)
    row = report.results[0]
    assert row.status == "blocked" and row.retries == 0
    assert row.usage == Usage(input_tokens=10)
    assert row.cost_usd is None and report.exposure["settled"] == 0
    assert row.held_usd == report.exposure["held"] > 0


def test_rejected_large_reply_preserves_known_usage(tiny, store, monkeypatch):
    body = {
        "choices": [{"message": {"content": "x" * 1_000_001}}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 2},
    }
    report = mocked_provider(tiny, store, monkeypatch, "compatible", body)
    row = report.results[0]
    assert row.status == "error" and row.output is None
    assert row.usage == Usage(input_tokens=10, output_tokens=2)
    assert report.exposure == {"settled": 0.00003, "held": 0}
    assert "x" * 100 not in report.model_dump_json()


def test_partial_usage_limits_later_calls_without_inventing_totals(engine, tiny):
    limits = []

    async def partial(turn, spec, limit):
        limits.append(limit)
        if turn.turn == 1:
            return Reply(calls=[Call(name="list")], usage=Usage(input_tokens=8))
        return Reply(output="hello", usage=Usage(input_tokens=3))

    engine.registry.adapter("partial", partial, version="1")
    tiny.agents = [AgentSpec(name="partial", adapter="partial")]
    tiny.suite.tasks[0].allowed_tools = ["list"]
    tiny.suite.tasks[0].limits.max_tokens = 10
    row = engine.run(tiny).results[0]
    assert limits == [10, 2]
    assert row.status == "blocked" and row.reason == "Token limit exceeded"
    assert row.usage == Usage(input_tokens=11) and row.cost_usd is None


def test_immutable_versions_compare_json_types(store):
    first = {"input": {"flag": True}, "other": 2}
    store.put("suite", "demo", "1", first)
    assert store.put("suite", "demo", "1", dict(reversed(first.items()))) == first
    with pytest.raises(RunConflict):
        store.put("suite", "demo", "1", {"input": {"flag": 1}, "other": 2})
    assert store.item("suite", "demo", "1")["input"]["flag"] is True


def test_missing_sdk_never_acquires_a_hold(engine, tiny, monkeypatch):
    monkeypatch.setitem(sys.modules, "agents", None)
    monkeypatch.setenv("OPENAI_API_KEY", "offline-fixture")
    tiny.agents = [AgentSpec(name="fixture", adapter="openai-agents", price=CARD)]
    report = engine.run(tiny, approval=engine.quote(tiny)["approval"])
    row = report.results[0]
    assert row.status == "blocked" and "evalspindle[agents]" in row.reason
    assert row.calls == 0 and not any(e.kind == "request" for e in row.events)
    assert report.exposure == {"held": 0, "settled": 0}


def test_retry_accounts_for_both_responses_and_restarts_workspace(tiny, store):
    calls = []

    def handle(req):
        calls.append(req.url.path)
        data = {
            "usage": {"prompt_tokens": 10, "completion_tokens": 2},
            "choices": [] if len(calls) == 1 else [{"message": {"content": "hello"}}],
        }
        return httpx.Response(200, json=data)

    tiny.retries = 1
    tiny.agents = [
        AgentSpec(
            name="fixture", adapter="compatible", endpoint="https://example.invalid/v1", price=CARD
        )
    ]
    engine = Engine(store, Registry(Provider(httpx.MockTransport(handle))))
    report = engine.run(tiny, approval=engine.quote(tiny)["approval"])
    row = report.results[0]
    assert row.status == "passed" and len(calls) == row.calls == 2
    assert row.errors == row.retries == 1
    assert row.usage == Usage(input_tokens=20, output_tokens=4)
    assert report.exposure == {"settled": 0.00006, "held": 0}
    assert [e.attempt for e in row.events if e.kind == "cleanup"] == [1, 2]
