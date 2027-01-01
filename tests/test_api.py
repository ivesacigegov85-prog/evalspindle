import time

import pytest
from fastapi.testclient import TestClient

from evalspindle import AgentSpec, Plan, builtin, parse_suite
from evalspindle.api.app import create_app
from evalspindle.api.demo import seed


@pytest.fixture
def web(store, tmp_path):
    with TestClient(create_app(store=store, static_path=tmp_path)) as c:
        yield c


def wait(web, uid):
    for _ in range(250):
        status = web.get(f"/api/runs/{uid}/progress").json()
        if status["status"] not in {"running", "queued"}:
            return status
        time.sleep(0.01)
    pytest.fail("Run never finished")


def test_api_workflow(web, tiny):
    assert web.get("/api/health").json()["database"] == "SQLite"
    assert web.get("/api/openapi.json").status_code == 200
    assert web.get("/").json()["schema"] == "/api/openapi.json"
    assert web.get("/api/runs").json() == []
    assert len(web.get("/api/suites").json()) == 14
    assert web.get("/api/suites/starter").json()["name"] == "Starter 10"
    assert web.get("/api/suites/undefined").status_code == 404
    assert len(web.get("/api/agents").json()["integrations"]) == 8
    prompt = {"name": "hello", "text": "Speak clearly", "version": "v1"}
    assert web.post("/api/prompts", json=prompt).status_code == 201
    assert web.post("/api/prompts", json={**prompt, "text": "Edited"}).status_code == 409
    assert web.get("/api/prompts").json()[0]["data"]["text"] == "Speak clearly"
    assert (
        web.post("/api/agents", json={"name": "myagent", "model": "reference"}).status_code == 201
    )
    assert web.post("/api/agents", json={"name": "quick"}).status_code == 409
    assert web.get("/api/agents").json()["saved"][0]["name"] == "myagent"
    content = tiny.suite.model_dump(mode="json")
    entry = {"id": "tiny", "version": "2", "suite": content}
    assert web.post("/api/suites", json=entry).status_code == 201
    assert web.post("/api/suites", json={**entry, "id": "core"}).status_code == 409
    assert web.get("/api/suites/tiny?version=2").json() == content
    assert len(web.get("/api/suites").json()) == 15
    file = web.get("/api/suites/tiny/download?version=2").text
    assert parse_suite(file) == tiny.suite
    assert web.post("/api/parse", json={"text": file}).json() == content
    assert web.post("/api/parse", json={"text": "["}).status_code == 422
    tiny.agents.append(AgentSpec.local("quick"))
    tiny.repeats = 2
    tiny.weights = {"stability": 4.5}
    plan = tiny.model_dump(mode="json")
    assert web.post("/api/quote", json=plan).json()["estimated_ceiling_usd"] == 0
    result = web.post("/api/runs", json={"plan": plan})
    assert result.status_code == 202
    uid = result.json()["id"]
    assert wait(web, uid)["status"] == "completed"
    base = f"/api/runs/{uid}"
    report = web.get(base).json()
    assert len(report["results"]) == 4
    assert "events" not in web.get(base + "?lite=true").json()["results"][0]
    assert web.get(base + "/trials/reference/echo/1").json() == report["results"][0]
    assert web.get(base + "/trials/quick/echo/2").json() == report["results"][3]
    assert report["results"][3]["dimensions"]["stability"] == 1
    assert web.get(base + "/reports/json").json() == report
    assert web.get(base + "/reports/bad").status_code == 404
    assert web.post(base + "/pause").status_code == 409
    assert web.post("/api/runs", json={"plan": plan, "resume": uid}).status_code == 409
    comp = web.post(
        "/api/compare",
        json={"before": uid, "after": uid, "base": "reference", "candidate": "quick"},
    )
    assert comp.json()["gate"]["passed"]
    assert len(web.get("/api/runs").json()) == 1


def test_api_boundaries(web, tiny):
    assert web.get("/api/health", headers={"Host": "unexpected.invalid"}).status_code == 400
    assert (
        web.post(
            "/api/quote", headers={"origin": "https://unexpected.invalid"}, json={}
        ).status_code
        == 403
    )
    assert (
        web.post("/api/quote", headers={"sec-fetch-site": "cross-site"}, json={}).status_code == 403
    )
    assert web.post("/api/quote", content="hello").status_code == 415
    assert web.post("/api/quote", content="a" * 2_000_001).status_code == 413
    bad = web.post("/api/prompts", json={"token": "secret-value"})
    assert bad.status_code == 422 and "secret-value" not in bad.text
    assert (
        web.post(
            "/api/prompts", json={"name": "x", "text": "sk-sensitivetext", "version": "2"}
        ).status_code
        == 403
    )
    for a in (
        {"name": "x", "adapter": "command", "command": ["anything"]},
        {"name": "x", "adapter": "openai", "model": "gpt-6-luna"},
        {"name": "x", "adapter": "ollama", "model": "abc:4"},
        {"name": "x", "adapter": "python", "target": "anything:a"},
    ):
        assert web.post("/api/agents", json=a).status_code == 403
    tiny.concurrency = 18
    assert web.post("/api/quote", json=tiny.model_dump(mode="json")).status_code == 422
    assert web.get("/api/runs/absent/progress").status_code == 404


def test_enabled_models_are_quoted_never_dispatched(store, tiny):
    with TestClient(create_app(store=store, allow_models=True)) as client:
        tiny.agents = [AgentSpec(name="m", adapter="openai", model="gpt-6-luna")]
        plan = tiny.model_dump(mode="json")
        assert client.post("/api/quote", json=plan).json()["requires_approval"]
        assert client.post("/api/runs", json={"plan": plan}).status_code == 403
        assert client.post("/api/quote", json={**plan, "run_usd": 3}).status_code == 403
        plan["agents"][0]["key_env"] = "MY_KEY"
        assert client.post("/api/quote", json=plan).status_code == 403


def test_pause_and_resume(web, monkeypatch):
    import asyncio

    from evalspindle.runners.trial import Trial

    real = Trial.execute

    async def paced(self, ws):
        await asyncio.sleep(0.012)
        await real(self, ws)

    monkeypatch.setattr(Trial, "execute", paced)
    plan = Plan(suite=builtin("starter"), repeats=3, concurrency=1).model_dump(mode="json")
    uid = web.post("/api/runs", json={"plan": plan}).json()["id"]
    assert web.post("/api/runs", json={"plan": plan}).status_code == 409
    assert web.post(f"/api/runs/{uid}/pause").status_code == 202
    assert wait(web, uid)["status"] == "paused"
    assert web.post("/api/compare", json={"before": uid, "after": uid}).status_code == 409
    assert web.post("/api/runs", json={"plan": plan, "resume": uid}).status_code == 202
    assert wait(web, uid)["completed"] == 30


def test_demo_seed(store):
    with TestClient(create_app(store=store, demo=True)) as client:
        rows = client.get("/api/runs").json()
        assert len(rows) == 10 and all(row["completed"] == row["total"] for row in rows)
        assert rows[0]["summary"]["unknown_cost_count"] == 0
        seed(store)
        assert client.get("/api/runs").json() == rows
