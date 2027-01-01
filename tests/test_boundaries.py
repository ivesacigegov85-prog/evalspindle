from __future__ import annotations

import sys
import time

import pytest

from evalspindle import AgentSpec, Report
from evalspindle.adapters.providers import credential
from evalspindle.core.pricing import LOCAL
from evalspindle.core.safety import PolicyViolation


def test_loopback_does_not_receive_unrelated_key(engine, tiny, monkeypatch):
    monkeypatch.setenv("COMPATIBLE_API_KEY", "private-fixture")
    client = AgentSpec(
        name="cpu",
        model="local",
        adapter="compatible",
        endpoint="http://127.0.0.1:19091/v1",
        price=LOCAL,
    )
    assert credential(client) == ""
    tiny.agents = [client]
    preview = engine.quote(tiny)
    assert preview["requires_approval"] and preview["estimated_ceiling_usd"] == 0
    assert preview["price_cards"][0]["endpoint"] == client.endpoint
    with pytest.raises(PolicyViolation):
        engine.run(tiny)
    client.key_env = "COMPATIBLE_API_KEY"
    assert credential(client) == "private-fixture"
    client.endpoint = "https://example.invalid/v1"
    with pytest.raises(PolicyViolation, match="price"):
        engine.quote(tiny)


@pytest.mark.parametrize("field", ["id", "category", "version"])
def test_private_metadata_never_reaches_summary(field, monkeypatch, engine, tiny):
    monkeypatch.setenv("OPENAI_API_KEY", "secret-fixture-only")
    setattr(tiny.suite.tasks[0], field, "secret-fixture-only")
    with pytest.raises(PolicyViolation, match="Sensitive"):
        engine.run(tiny)
    assert not engine.store.recent()


def test_redact_command_and_custom_variable(engine, tiny, monkeypatch):
    monkeypatch.setenv("CUSTOM_AUTH", "someone-private")
    script = 'print(\'{"output":"someone-private"}\')'
    tiny.agents = [
        AgentSpec(
            name="child",
            adapter="command",
            command=[sys.executable, "-c", script],
            key_env="CUSTOM_AUTH",
        )
    ]
    report = engine.run(tiny)
    assert "someone-private" not in report.model_dump_json()
    assert "someone-private" not in Report.read(engine.store, report.id).model_dump_json()
    assert report.results[0].output == "[redacted]"


def test_no_deadlock_on_oversized_output(engine, tiny):
    script = "import sys; sys.stdout.write('x' * 6000000)"
    tiny.agents = [
        AgentSpec(name="chatty", adapter="command", command=[sys.executable, "-c", script])
    ]
    tiny.suite.tasks[0].limits.timeout_s = 12
    start = time.monotonic()
    result = engine.run(tiny).results[0]
    assert time.monotonic() - start < 12
    assert result.status == "error" and "1 MB" in (result.reason or "")


def test_stale_job_can_resume_without_showing_as_running(store, monkeypatch):
    from evalspindle.storage.database import LEASE_SECONDS, RunConflict

    old = store.begin("pending", "test", "v1", {}, 1)
    assert store.progress("pending")["status"] == "running"
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now + LEASE_SECONDS + 1)
    assert store.get("pending")["status"] == "paused"
    assert store.recent()[0]["status"] == "paused"
    assert store.progress("pending")["error"] == "Worker lease expired"
    current = store.begin("pending", "test", "v1", {}, 1, resume=True)
    assert current != old
    with pytest.raises(RunConflict):
        store.heartbeat("pending", old)
    assert store.progress("pending")["status"] == "running"
    with pytest.raises(KeyError):
        store.progress("missing")
