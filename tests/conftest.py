import pytest

from evalspindle import Engine, Plan, Store, Suite, Task


@pytest.fixture(autouse=True)
def isolate_env(monkeypatch, tmp_path):
    for k in (
        "OPENAI_API_KEY",
        "OPENAI_ADMIN_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "COMPATIBLE_API_KEY",
        "GITHUB_STEP_SUMMARY",
        "EVALSPINDLE_DEMO",
    ):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("EVALSPINDLE_DB", str(tmp_path / "default.sqlite"))
    monkeypatch.setenv("OPENAI_AGENTS_DISABLE_TRACING", "1")


@pytest.fixture
def store():
    with Store(":memory:") as s:
        yield s


@pytest.fixture
def engine(store):
    return Engine(store)


@pytest.fixture
def tiny():
    return Plan(
        suite=Suite(
            name="Mini",
            tasks=[
                Task(
                    id="echo",
                    name="Echo",
                    input={"value": "hello"},
                    description="Return the value",
                    expected="hello",
                )
            ],
        )
    )
