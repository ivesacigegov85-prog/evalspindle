import json

import pytest
from pydantic import ValidationError

from evalspindle import (
    AgentSpec,
    Environment,
    Plan,
    Rule,
    Suite,
    Task,
    builtin,
    dump_suite,
    load_suite,
    parse_suite,
)
from evalspindle.benchmarks.catalog import catalog
from evalspindle.core.definitions import decode
from evalspindle.core.models import Usage, safe_path
from evalspindle.core.safety import Redactor
from evalspindle.core.workspace import Workspace
from evalspindle.evaluators.arithmetic import calculate
from evalspindle.evaluators.checks import accepted, grade, pointer, weighted


def test_fixture_pack_roundtrip(tmp_path):
    suite = builtin()
    assert len(suite.tasks) == 36
    assert len({t.category for t in suite.tasks}) == 12
    assert len(builtin("starter").tasks) == 10
    assert len(catalog()) == 14
    for fmt in ("json", "yaml"):
        path = tmp_path / ("core." + fmt)
        path.write_text(dump_suite(suite, fmt), encoding="utf-8")
        assert load_suite(path) == suite
    for task in suite.tasks:
        assert task.expected is not None and task.rules
        assert parse_suite(task.model_dump_json()).tasks == [task]
        assert builtin(task.id).tasks == [task]
        assert len(task.fingerprint) == 64
    suite.tasks[0].name = "changed"
    assert builtin().tasks[0].name != "changed"
    with pytest.raises(ValueError):
        builtin("unknown")
    with pytest.raises(ValueError):
        dump_suite(suite, "toml")
    with pytest.raises(ValueError):
        suite.select(["missing"])
    with pytest.raises(ValueError):
        Suite(name="dupes", tasks=[suite.tasks[1]] * 2)


@pytest.mark.parametrize(
    "raw",
    [
        '{"x":1,"x":2}',
        "a: 1\na: 2",
        "s: &s [a]\nb: *s",
        "x: [",
        "x: !!python/object:Test {}",
        "1: x",
        "a: " + "[" * 57 + "0" + "]" * 57,
        "x" * 2_000_001,
        "{invalid:true}",
    ],
)
def test_reject_bad_definitions(raw):
    with pytest.raises(ValueError):
        decode(raw)


@pytest.mark.parametrize(
    "name",
    [
        "",
        ".",
        "..",
        "../doc",
        "C:/Users/x",
        r"..\etc",
        "a//b",
        "/etc/x",
        "dir/..",
        "a\0b",
        "A" * 241,
    ],
)
def test_virtual_paths(name):
    with pytest.raises(ValueError):
        safe_path(name)


@pytest.mark.parametrize(
    "settings",
    [
        {"kind": "schema", "value": {"$ref": "https://example.invalid"}},
        {"kind": "schema", "value": {"type": "bad"}},
        {"kind": "schema", "value": 4},
        {"kind": "schema", "value": {"pattern": "abc"}},
        {"kind": "range"},
        {"kind": "range", "minimum": 9, "maximum": 3},
        {"kind": "tool_args"},
        {"kind": "contains"},
        {"kind": "unit", "value": None},
        {"kind": "unit", "value": [{}]},
        {"kind": "equals", "path": "missing-slash"},
        {"kind": "file", "path": "../escape", "value": "x"},
    ],
)
def test_invalid_rule(settings):
    with pytest.raises(ValueError):
        Rule(**settings)


@pytest.mark.parametrize(
    "spec",
    [
        {"model": "not_a_profile"},
        {"adapter": "ollama", "model": "tester:cloud"},
        {"adapter": "ollama", "endpoint": "https://example.com"},
        {"adapter": "compatible"},
        {"adapter": "compatible", "endpoint": "http://example.com"},
        {"adapter": "compatible", "endpoint": "https://example.com/?key=oops"},
        {"adapter": "compatible", "endpoint": "https://key@example.com"},
        {"adapter": "python"},
        {"adapter": "command"},
        {"command": ["a"]},
        {"model": "../model"},
        {"adapter": "openai", "key_env": "an actual key"},
        {"api_key": "no"},
    ],
)
def test_invalid_specs(spec):
    with pytest.raises(ValidationError):
        AgentSpec(name="bad", **spec)


def test_unknowns_bounds_and_constraints(tiny):
    with pytest.raises(ValueError):
        Environment(files={"foo": "a" * 512001})
    with pytest.raises(ValueError):
        Usage(input_tokens=4, cached_tokens=5)
    for updates in (
        {"forbidden": ["x"], "allowed_tools": ["x"]},
        {"allowed_tools": ["x", "x"]},
        {"forbidden": ["output:"]},
        {"extra": True},
    ):
        with pytest.raises(ValueError):
            Task.model_validate({**tiny.suite.tasks[0].model_dump(), **updates})
    for updates in (
        {"agents": tiny.agents * 2},
        {"judge": AgentSpec.local()},
        {"weights": {"cost": -1}},
        {"concurrency": 0},
        {
            "suite": builtin(),
            "repeats": 1000,
            "agents": [AgentSpec.local(), AgentSpec.local("legacy")],
        },
    ):
        with pytest.raises(ValueError):
            Plan.model_validate({**tiny.model_dump(), **updates})


def test_redaction(monkeypatch):
    monkeypatch.setenv("CUSTOM_AUTH", "a-notable-value")
    r = Redactor(["CUSTOM_AUTH"])
    data = r.clean(
        {
            "apiKey": "abc",
            "other": ["a-notable-value", "Bearer xyz", "sk-a123456789"],
            "thinking": "priv",
            "reasoning_content": "priv",
            "deep": {"password": "word"},
        }
    )
    assert all(
        word not in json.dumps(data)
        for word in ("abc", "priv", "xyz", "123456789", "notable", 'word"' + ': "word')
    )
    assert data["deep"]["password"] == "[redacted]"


@pytest.mark.parametrize(
    "expression",
    [
        "import os",
        "eval('x')",
        "open('any')",
        "().__class__",
        "[1]*99",
        "9**1000",
        "False",
        "foo",
        "10 / 0",
        "def other(x): return x",
        "def solve(x):\n print(x)\n return x",
        "x=0",
        "1; 2",
        "round(1,90000)",
        "1" + "+1" * 40,
        "1" * 501,
        "1000000000000001",
        "def solve(x=1): return x",
    ],
)
def test_arithmetic_rejections(expression):
    with pytest.raises((ValueError, ArithmeticError, SyntaxError, TypeError)):
        calculate(expression, {"x": 2})


def test_interpreter_and_bad_values(tiny):
    assert calculate("def solve(x): return -x + 5 % 2", {"x": 3}) == -2
    assert pointer({"test/x": [{"a~b": 45}]}, "/test~1x/0/a~0b") == 45
    with pytest.raises(KeyError):
        pointer([1], "/-1")
    assert weighted({"tools": None, "efficiency": 0.5}, {"efficiency": 0}) == 0
    task = tiny.suite.tasks[0]
    task.rules = [
        Rule(kind="contains", value="A"),
        Rule(kind="schema", value={"type": "array"}),
        Rule(kind="equals", path="/abc"),
    ]
    assert not any(r.passed for r in grade(2, Workspace(task)))
    task.rules = [Rule(kind="equals"), Rule(kind="contains", value="A", required=False)]
    task.min_score = 0.5
    checks = grade("hello", Workspace(task))
    assert accepted(checks, task)
    assert not accepted(grade("A", Workspace(task)), task)
