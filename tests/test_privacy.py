"""Local negative controls for data the public event stream should never carry."""

import json
import sys

import pytest

from evalspindle import AgentSpec, Reply, Report, Usage, analyze
from evalspindle.adapters.providers import InvalidAnswer, visible
from evalspindle.core.safety import MASK, Redactor, public_text
from evalspindle.reports.export import EXTENSIONS, render


@pytest.mark.parametrize(
    "value",
    [
        'sent {"authorization": "Bearer sentinel password", "n": 2}',
        "log {'api_key': 'sentinel with spaces'}",
        'config {"client_secret":"first \\"sentinel\\" last"}',
        "Authorization: Basic sentinel",
        "Cookie: a=one; b=sentinel",
        "log data\nSet-Cookie: session=sentinel; HttpOnly\nnext",
        "Error for postgresql+psycopg://user:sentinel@example.invalid/db",
        "task https://user:sentinel@invalid.example/v1",
        "proxy-authorization: bearer sentinel",
        "access_token=sentinel",
    ],
)
def test_inline_secrets_and_quoted_fields(value):
    cleaned = Redactor().text(value)
    assert "sentinel" not in cleaned and MASK in cleaned


def test_fields_and_ordinary_public_measurements():
    item = Redactor().clean(
        {
            "reasoningDetails": "sentinel",
            "reasoning_content": "sentinel",
            "nested": [
                {
                    "chainOfThought": "sentinel",
                    "thought_signature": "sentinel",
                    "redacted_thinking": "sentinel",
                    "encryptedContent": "sentinel",
                    "thinkingBlocks": "sentinel",
                    "hidden_states": "sentinel",
                }
            ],
            "input_tokens": 12,
            "cache_write_tokens": 3,
            "url": "https://docs.example.invalid/api",
            "example": "basic arithmetic for reading a token count",
        }
    )
    assert "sentinel" not in json.dumps(item)
    assert item == {
        "nested": [{}],
        "input_tokens": 12,
        "cache_write_tokens": 3,
        "url": "https://docs.example.invalid/api",
        "example": "basic arithmetic for reading a token count",
    }


def test_private_blocks_are_dropped_before_protocol_parsing():
    assert public_text("a < b and b > c") == "a < b and b > c"
    assert public_text("keep<think>x<analysis>y</analysis>z</think>me") == "keepme"
    assert public_text("sentinel</THINK>answer") == "answer"
    assert public_text("keep<reasoning>sentinel") == "keep"
    usage = Usage(input_tokens=11, output_tokens=7)
    assert visible('<thinking>sentinel</thinking>\n{"final":"ok"}', usage) == Reply(
        output="ok", usage=usage
    )
    assert visible('{"reasoningDetails":"sentinel","final":0}', usage).output == 0
    assert visible("{ }", usage).output == {}
    for bad in ('{"thinking":"sentinel"}', "<think>sentinel"):
        with pytest.raises(InvalidAnswer) as exc:
            visible(bad, usage)
        assert exc.value.usage == usage and exc.value.public is None


def test_evidence_redaction_across_process_storage_and_six_formats(engine, tiny):
    payload = {
        "status": "public",
        "answer": "<think>sentinel</think>visible",
        "reasoning_details": "sentinel",
        "header": '{"authorization":"Bearer sentinel"}',
        "danger": "postgresql://user:sentinel@invalid.example/test",
    }
    tiny.agents = [
        AgentSpec(
            name="process",
            adapter="command",
            command=[
                sys.executable,
                "-c",
                "print(" + repr(json.dumps({"output": payload})) + ")",
            ],
        )
    ]
    tiny.suite.tasks[0].rules[0].kind = "contains"
    tiny.suite.tasks[0].rules[0].value = "public"
    report = engine.run(tiny)
    assert report.results[0].output["answer"] == "visible"
    recovered = Report.read(engine.store, report.id)
    assert "sentinel" not in recovered.model_dump_json()
    for fmt in EXTENSIONS:
        assert "sentinel" not in render(recovered, fmt)


def test_altered_definition_cannot_be_used_as_evidence(engine, tiny):
    baseline = engine.run(tiny)
    changed = baseline.model_copy(deep=True)
    changed.manifest["plan"]["suite"]["tasks"][0]["expected"] = "different"
    with pytest.raises(ValueError, match="fingerprint"):
        analyze(baseline, changed)
    with pytest.raises(ValueError, match="fingerprint"):
        engine.run(tiny, baseline=changed)
    assert len(engine.store.recent()) == 1
