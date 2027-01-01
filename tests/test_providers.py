"""Real protocol clients with in-process HTTP transports. No external traffic."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import httpx
import pytest

from evalspindle import AgentSpec, Engine, Price, Registry, Store, Usage
from evalspindle.adapters.providers import Provider, extract, request_for, visible
from evalspindle.core.pricing import OPENAI, estimate, reserve_amount, units
from evalspindle.core.safety import AgentError, PolicyViolation
from evalspindle.storage.database import RunConflict


def response(text='{"final":"hello"}', tokens=100):
    return {
        "id": "resp_fixture",
        "created_at": 1700000000,
        "object": "response",
        "model": "gpt-6-luna",
        "status": "completed",
        "output": [
            {
                "type": "message",
                "id": "msg_1",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ],
        "usage": {
            "input_tokens": tokens,
            "output_tokens": 20,
            "total_tokens": tokens + 20,
            "input_tokens_details": {"cached_tokens": 5, "cache_write_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }


def configure(tiny, store, monkeypatch, handler):
    monkeypatch.setenv("OPENAI_API_KEY", "shadow-value-sentinel")
    tiny.agents = [AgentSpec(name="luna", adapter="openai", model="gpt-6-luna")]
    return Engine(store, Registry(Provider(transport=httpx.MockTransport(handler))))


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        ('{"tool":"sum","arguments":[8,11]}', "Invalid tool request"),
        (
            '{"tool":"not valid","arguments":{"password":"fictional","thinking":"private"}}',
            "Invalid tool request",
        ),
        ("", "no visible answer"),
    ],
)
def test_invalid_answer_retains_usage_without_dispatch(tiny, store, monkeypatch, answer, reason):
    e = configure(tiny, store, monkeypatch, lambda _: httpx.Response(200, json=response(answer)))
    report = e.run(tiny, approval=e.quote(tiny)["approval"])
    row = report.results[0]
    assert row.status == "error" and reason in row.reason
    assert (row.calls, row.tool_calls, row.errors) == (1, 0, 1)
    assert row.usage.input_tokens == 100 and row.usage.output_tokens == 20
    assert report.exposure["held"] == 0 and report.exposure["settled"] == row.cost_usd > 0
    assert not any(event.kind == "tool_call" for event in row.events)
    if answer:
        assert any(event.kind == "output" for event in row.events)
    assert "fictional" not in report.model_dump_json()
    assert '"thinking"' not in report.model_dump_json()


@pytest.mark.parametrize(
    "kind,model,data,path,inp,out,cache",
    [
        ("openai", "gpt-6-luna", response(), "/v1/responses", 100, 20, 5),
        (
            "anthropic",
            "claude-haiku-4-5",
            {
                "content": [
                    {"type": "thinking", "thinking": "hidden-sentinel"},
                    {"type": "text", "text": '{"final":"hello"}'},
                ],
                "usage": {
                    "input_tokens": 70,
                    "cache_read_input_tokens": 10,
                    "cache_creation_input_tokens": 20,
                    "output_tokens": 5,
                },
            },
            "/v1/messages",
            100,
            5,
            10,
        ),
        (
            "gemini",
            "gemini-3.5-flash-lite",
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "hidden-sentinel", "thought": True},
                                {"text": "hello"},
                            ]
                        }
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 15,
                    "totalTokenCount": 25,
                    "thoughtsTokenCount": 3,
                    "candidatesTokenCount": 7,
                },
            },
            "/v1beta/models/gemini-3.5-flash-lite:generateContent",
            15,
            10,
            None,
        ),
        (
            "ollama",
            "tiny:2b",
            {
                "message": {"content": "hello", "thinking": "hidden-sentinel"},
                "prompt_eval_count": 88,
                "eval_count": 2,
                "prompt_eval_cached_count": 3,
            },
            "/api/chat",
            88,
            2,
            3,
        ),
        (
            "compatible",
            "team/a",
            {
                "choices": [
                    {"message": {"content": "hello", "reasoning_content": "hidden-sentinel"}}
                ],
                "usage": {"prompt_tokens": 37, "completion_tokens": 8},
            },
            "/v1/chat/completions",
            37,
            8,
            None,
        ),
    ],
)
def test_wire_protocols(tiny, store, kind, model, data, path, inp, out, cache, monkeypatch):
    seen = []
    monkeypatch.setenv("CUSTOM_CRED", "not-a-real-key")

    def handle(req):
        seen.append(req)
        assert req.url.path == path and "not-a-real-key" not in str(req.url)
        assert "not-a-real-key" not in req.content.decode()
        if kind != "ollama":
            assert any("not-a-real-key" in v for v in req.headers.values())
        return httpx.Response(200, json=data)

    engine = Engine(store, Registry(Provider(httpx.MockTransport(handle))))
    extra = (
        {} if kind != "compatible" else {"endpoint": "https://example.invalid/v1", "price": OPENAI}
    )
    tiny.agents = [
        AgentSpec(name="test", adapter=kind, model=model, key_env="CUSTOM_CRED", **extra)
    ]
    preview = engine.quote(tiny)
    assert preview["requires_approval"]
    assert preview["price_cards"][0]["price"]["source"]
    with pytest.raises(PolicyViolation):
        engine.run(tiny)
    assert not store.recent() and not seen
    result = engine.run(tiny, approval=preview["approval"])
    assert len(seen) == 1
    assert result.summary["passed"] == 1, result.results[0].reason
    assert result.summary["input_tokens"] == inp and result.summary["output_tokens"] == out
    assert result.summary["cached_tokens"] == cache
    assert (result.summary["cost_usd"] == 0) == (kind == "ollama")
    assert result.exposure["settled"] == result.summary["cost_usd"] and not result.exposure["held"]
    assert "not-a-real-key" not in result.model_dump_json()
    assert "hidden-sentinel" not in result.model_dump_json()
    tiny.repeats = 2
    with pytest.raises(PolicyViolation):
        engine.run(tiny, approval=preview["approval"])
    assert len(seen) == 1


async def test_actual_agents_sdk_on_local_transport(tiny, store, monkeypatch):
    pytest.importorskip("agents")
    import httpx2
    from openai import AsyncOpenAI

    requests = []

    async def handle(req):
        requests.append(req)
        return httpx2.Response(200, json=response())

    monkeypatch.setenv("OPENAI_API_KEY", "in-memory-only")
    http = httpx2.AsyncClient(transport=httpx2.MockTransport(handle))
    async with AsyncOpenAI(
        api_key="offline", base_url="https://example.invalid/v1", max_retries=0, http_client=http
    ) as client:
        e = Engine(store, Registry(Provider(sdk_client=client)))
        tiny.agents = [AgentSpec(name="sdk", adapter="openai-agents", model="gpt-6-luna")]
        report = await e.run_async(tiny, approval=e.quote(tiny)["approval"])
        assert report.results[0].status == "passed", report.results[0].reason
        assert len(requests) == 1 and requests[0].url.path == "/v1/responses"
        assert report.summary["cached_tokens"] == 5 and report.summary["input_tokens"] == 100


@pytest.mark.parametrize("redirect", [False, True])
async def test_managed_sdk_transport_closes_and_refuses_redirects(
    tiny, store, monkeypatch, redirect
):
    """Exercise normal SDK construction, replacing only the last network transport."""
    pytest.importorskip("agents")
    import httpx2
    import openai

    requests = []
    clients = []
    create = openai.DefaultAsyncHttpxClient

    async def handle(req):
        requests.append(req)
        if redirect:
            return httpx2.Response(307, headers={"Location": "https://example.invalid/other"})
        return httpx2.Response(200, json=response())

    def build(**kwargs):
        assert kwargs["trust_env"] is False
        assert kwargs["follow_redirects"] is False
        client = create(transport=httpx2.MockTransport(handle), **kwargs)
        clients.append(client)
        return client

    # Deny sockets independently of the mock, including on an unexpected SDK path.
    def deny(*args, **kwargs):
        pytest.fail("An SDK fixture attempted an actual connection")

    monkeypatch.setattr("socket.socket.connect", deny)
    monkeypatch.setattr(openai, "DefaultAsyncHttpxClient", build)
    monkeypatch.setenv("OPENAI_API_KEY", "in-memory-only")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.invalid/untrusted")
    tiny.agents = [AgentSpec(name="sdk", adapter="openai-agents", model="gpt-6-luna")]
    engine = Engine(store)
    report = await engine.run_async(tiny, approval=engine.quote(tiny)["approval"])
    assert len(clients) == 1 and clients[0].is_closed
    assert [str(req.url) for req in requests] == ["https://api.openai.com/v1/responses"]
    assert report.results[0].status == ("error" if redirect else "passed")
    if redirect:
        assert report.summary["cost_usd"] is None
    else:
        assert report.summary["input_tokens"] == 100


@pytest.mark.parametrize("limit", ["task", "run", "daily", "tokens", "missing-key", "sensitive"])
def test_no_network_when_denied(tiny, store, monkeypatch, limit):
    seen = []
    e = configure(tiny, store, monkeypatch, lambda req: seen.append(req))
    if limit == "task":
        tiny.suite.tasks[0].limits.max_usd = 0
    if limit == "run":
        tiny.run_usd = 0
    if limit == "daily":
        tiny.daily_usd = 0
    if limit == "tokens":
        tiny.suite.tasks[0].limits.max_tokens = 12
    if limit == "missing-key":
        monkeypatch.delenv("OPENAI_API_KEY")
    if limit == "sensitive":
        tiny.suite.tasks[0].input["api_key"] = "private-test"
    report = e.run(tiny, approval=e.quote(tiny)["approval"])
    assert report.summary["statuses"] == {"blocked": 1}
    assert not seen and not report.exposure["held"]
    assert "private-test" not in report.model_dump_json()


@pytest.mark.parametrize(
    "failure", ["missing", "http", "bad", "large", "network", "over", "timeout"]
)
def test_held_or_overrun_fails_closed(tiny, store, monkeypatch, failure):
    hits = []

    async def handler(req):
        hits.append(req.url.path)
        if failure == "missing":
            data = response()
            del data["usage"]
            return httpx.Response(200, json=data)
        if failure == "http":
            return httpx.Response(429, text="do not log")
        if failure == "bad":
            return httpx.Response(200, json={})
        if failure == "large":
            return httpx.Response(200, content=b"x" * 2_000_001)
        if failure == "network":
            raise httpx.ConnectTimeout("do not log")
        if failure == "timeout":
            await asyncio.sleep(0.2)
        return httpx.Response(200, json=response(tokens=100000))

    e = configure(tiny, store, monkeypatch, handler)
    if failure == "timeout":
        tiny.suite.tasks[0].limits.timeout_s = 0.05
    tiny.retries = 2
    report = e.run(tiny, approval=e.quote(tiny)["approval"])
    assert not report.summary["passed"]
    assert len(hits) == 1
    if failure == "over":
        assert report.exposure["settled"] > 0 and report.results[0].status == "blocked"
    else:
        assert report.exposure["held"] > 0 and report.summary["cost_usd"] is None
        with pytest.raises(PolicyViolation):
            e.run(tiny, resume=report.id, approval=e.quote(tiny)["approval"])
    assert "do not log" not in report.model_dump_json()


def test_judge_separate_from_objective(tiny, store, monkeypatch):
    e = configure(
        tiny,
        store,
        monkeypatch,
        lambda req: httpx.Response(
            200, json=response('{"final":{"score":1,"verdict":"Looks fine"}}')
        ),
    )
    tiny.judge = tiny.agents[0]
    tiny.agents = [AgentSpec.local()]
    tiny.suite.tasks[0].expected = "no match"
    report = e.run(tiny, approval=e.quote(tiny)["approval"])
    row = report.results[0]
    assert row.status == "failed" and row.judge["score"] == 1 and row.judge["source"] == "llm"
    assert report.summary["cost_usd"] > 0 and row.calls == 2
    tiny.suite.tasks[0].limits.max_calls = 1
    row = e.run(tiny, approval=e.quote(tiny)["approval"]).results[0]
    assert row.judge["score"] is None and "error" in row.judge


@pytest.mark.parametrize("allowlist", [[], ["lookup"]])
def test_no_tool_instructions_without_an_available_action(tiny, store, monkeypatch, allowlist):
    sent = []

    def handler(req):
        sent.append(json.loads(req.content)["input"])
        return httpx.Response(200, json=response())

    engine = configure(tiny, store, monkeypatch, handler)
    task = tiny.suite.tasks[0]
    task.allowed_tools = allowlist
    if allowlist:
        task.limits.max_tools = 0
    report = engine.run(tiny, approval=engine.quote(tiny)["approval"])
    assert report.summary["passed"] == len(sent) == 1
    assert '"tools":{}' in sent[0] and "No tools are available" in sent[0]
    assert '{"final":value}' in sent[0] and '{"tool":' not in sent[0]
    assert '"expected"' not in sent[0]


def test_call_observations_and_hidden_fields(tiny, store, monkeypatch):
    calls = []

    def handler(req):
        calls.append(json.loads(req.content)["input"])
        if len(calls) == 1:
            return httpx.Response(
                200, json=response('{"tool":"lookup","arguments":{"key":"message"}}')
            )
        return httpx.Response(200, json=response())

    engine = configure(tiny, store, monkeypatch, handler)
    t = tiny.suite.tasks[0]
    t.allowed_tools = ["lookup"]
    t.limits.max_tools = 1
    t.environment.state["message"] = "hello"
    r = engine.run(tiny, approval=engine.quote(tiny)["approval"])
    assert r.summary["passed"] and r.summary["tool_calls"] == 1
    assert '"result":"hello"' in calls[1] and '"expected"' not in calls[0]
    assert '"tools":{"lookup":' in calls[0] and '"tools":{}' in calls[1]
    assert '{"final":value}' in calls[1] and '{"tool":' not in calls[1]
    assert r.summary["input_tokens"] == 200 and r.summary["cached_tokens"] == 10


def test_repeated_request_is_blocked_even_after_final_prompt(tiny, store, monkeypatch):
    def handler(req):
        return httpx.Response(200, json=response('{"tool":"list","arguments":{}}'))

    engine = configure(tiny, store, monkeypatch, handler)
    task = tiny.suite.tasks[0]
    task.allowed_tools = ["list"]
    task.limits.max_tools = 1
    row = engine.run(tiny, approval=engine.quote(tiny)["approval"]).results[0]
    assert row.status == "blocked" and row.reason == "Tool call limit reached"
    assert row.calls == 2 and row.tool_calls == 1
    assert sum(e.kind == "tool_call" for e in row.events) == 2
    assert sum(e.kind == "tool_result" for e in row.events) == 1
    requests = [e.data for e in row.events if e.kind == "request"]
    assert [r["available_tools"] for r in requests] == [["list"], []]
    assert [r["remaining_tools"] for r in requests] == [1, 0]


def test_estimates_and_usage():
    assert estimate(OPENAI, Usage(input_tokens=100, cached_tokens=5, output_tokens=20)) == 19550
    assert estimate(None, Usage()) is None
    assert (
        estimate(
            Price(input=1, output=2, source="user", as_of=date.today()),
            Usage(input_tokens=5, output_tokens=1, cached_tokens=2),
        )
        is None
    )
    assert units(0.1) == 100000000
    assert reserve_amount(OPENAI, 10, 10) == 7500
    assert visible("~~~json\n3\n~~~", Usage()).output == 3
    with pytest.raises(AgentError):
        visible("", Usage())
    with pytest.raises(PolicyViolation):
        request_for(AgentSpec.local(), "", 10, "")
    reply = extract(
        "gemini",
        {
            "candidates": [{"content": {"parts": [{"text": "yes"}]}}],
            "usageMetadata": {
                "promptTokenCount": 3,
                "candidatesTokenCount": 5,
                "thoughtsTokenCount": 2,
            },
        },
    )
    assert reply.usage.output_tokens == 7


def test_missing_price_and_usage(engine, tiny):
    tiny.agents = [AgentSpec(name="provider", adapter="openai", model="not-priced")]
    with pytest.raises(PolicyViolation, match="price"):
        engine.quote(tiny)
    tiny.agents[0].price = OPENAI
    assert engine.quote(tiny)["estimated_ceiling_usd"] > 0


def test_atomic_budget_across_independent_connections(tmp_path):
    path = tmp_path / "budget.db"
    barrier = Barrier(2)

    def job(i):
        with Store(path) as s:
            owner = s.begin(str(i), "race", "x", {}, 1)
            barrier.wait(timeout=10)
            try:
                return s.reserve(str(i), owner, "cell", 70, 100, 100, 100)
            except PolicyViolation:
                return None

    with ThreadPoolExecutor(2) as pool:
        holds = list(filter(None, pool.map(job, [1, 2])))
    assert len(holds) == 1
    with Store(path) as store:
        assert store.settle(holds[0], 45)
        assert store.exposure() == {"held": 0, "settled": 45 / 1e9}
        with pytest.raises(RunConflict):
            store.settle(holds[0], 1)
        with pytest.raises(ValueError):
            store.settle(holds[0], -1)
        with pytest.raises(PolicyViolation):
            store.reserve("x", "y", "z", 0, 5, 5, 5)
