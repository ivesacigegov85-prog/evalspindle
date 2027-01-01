"""Versioned contracts shared by the engine, wire adapters, CLI and API."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, date, datetime
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StringConstraints,
    field_validator,
    model_validator,
)

# Include changes to what an adapter sees in both the approval and resume identity.
TURN_PROTOCOL = "3"

Id = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=16000)]
Money = Annotated[float, Field(ge=0, le=100000)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Dimension = Literal[
    "completion", "correctness", "adherence", "tools", "efficiency", "cost", "stability"
]
Status = Literal["passed", "failed", "error", "timeout", "blocked", "cancelled"]
JsonMap = dict[str, JsonValue]
REMOTE = frozenset({"openai", "openai-agents", "anthropic", "gemini", "compatible", "ollama"})
BUILTINS = ("reference", "quick", "legacy")
TOOL_NAMES = (
    "read",
    "write",
    "move",
    "remove",
    "list",
    "lookup",
    "update",
    "calculate",
    "sort",
    "book",
    "draft",
)


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def canonical(data: object) -> str:
    if isinstance(data, BaseModel):
        data = data.model_dump(mode="json")
    return json.dumps(
        data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    )


def digest(data: object) -> str:
    return hashlib.sha256(canonical(data).encode("utf-8")).hexdigest()


def safe_path(name: str) -> str:
    """Use a portable, relative POSIX namespace even when the host runs Windows."""
    if (
        not name
        or len(name) > 240
        or name.startswith("/")
        or any(ch in name for ch in ("\\", ":", "\0"))
        or any(segment in {"", ".", ".."} for segment in name.split("/"))
        or PurePosixPath(name).is_absolute()
    ):
        raise ValueError("Expected a relative file path without drive or traversal")
    return name


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, hide_input_in_errors=True)


class Environment(Strict):
    files: dict[str, str] = Field(default_factory=dict, max_length=128)
    state: JsonMap = Field(default_factory=dict)

    @field_validator("files")
    @classmethod
    def portable(cls, files: dict[str, str]) -> dict[str, str]:
        for name in files:
            safe_path(name)
        if sum(len(v.encode()) for v in files.values()) > 512_000:
            raise ValueError("Fixture exceeds 512 KB")
        return files


class Limits(Strict):
    timeout_s: float = Field(default=30, gt=0, le=3600)
    max_calls: int = Field(default=10, ge=1, le=256)
    max_tools: int = Field(default=12, ge=0, le=256)
    max_tokens: int = Field(default=24000, ge=1, le=200000)
    max_usd: Money = 0.10


class Rule(Strict):
    kind: Literal[
        "equals",
        "contains",
        "not_contains",
        "range",
        "schema",
        "file",
        "absent",
        "state",
        "tool_order",
        "tool_args",
        "unit",
        "plugin",
        "length",
    ]
    path: str = Field(default="", max_length=300)
    value: JsonValue = None
    minimum: float | None = None
    maximum: float | None = None
    dimension: Dimension = "correctness"
    weight: float = Field(default=1, gt=0, le=1000)
    required: bool = True
    label: str = Field(default="", max_length=140)

    @model_validator(mode="after")
    def coherent(self) -> Self:
        if self.kind in {"file", "absent"}:
            safe_path(self.path)
        elif self.kind in {"tool_args", "plugin"}:
            if not self.path:
                raise ValueError("Tool or plugin name required")
        elif self.path and not self.path.startswith("/"):
            raise ValueError("Selectors use JSON Pointer, e.g. /items/0")
        if self.kind in {"range", "length"}:
            if self.maximum is None and self.minimum is None:
                raise ValueError("A numeric bound is required")
            if (
                self.minimum is not None
                and self.maximum is not None
                and self.minimum > self.maximum
            ):
                raise ValueError("Bounds are reversed")
        if self.kind == "schema":
            from .schema import validate_schema

            validate_schema(self.value)
        if self.kind in {"unit", "tool_order"} and not isinstance(self.value, list):
            raise ValueError("Expected a list")
        if self.kind == "unit" and (
            not isinstance(self.value, list)
            or not self.value
            or any(
                not isinstance(item, dict)
                or not isinstance(item.get("args"), dict)
                or "expected" not in item
                for item in self.value
            )
        ):
            raise ValueError("Each unit case needs args and expected")
        if (
            self.kind in {"contains", "not_contains", "tool_args", "file", "state"}
            and "value" not in self.model_fields_set
        ):
            raise ValueError("Explicit check value required")
        return self


class Task(Strict):
    id: Id
    name: Text
    description: Text
    version: Id = "1"
    category: Id = "custom"
    input: JsonMap
    environment: Environment = Field(default_factory=Environment)
    allowed_tools: list[Id] = Field(default_factory=list, max_length=64)
    forbidden: list[Text] = Field(default_factory=list, max_length=64)
    expected: JsonValue
    limits: Limits = Field(default_factory=Limits)
    rules: list[Rule] = Field(
        default_factory=lambda: [Rule(kind="equals")], min_length=1, max_length=64
    )
    min_score: Fraction = 1
    cleanup: Literal["discard", "snapshot"] = "discard"

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if len(set(self.allowed_tools)) != len(self.allowed_tools):
            raise ValueError("Tool names must be unique")
        if set(self.allowed_tools) & set(self.forbidden):
            raise ValueError("A tool cannot be required and forbidden")
        if any(f == "output:" for f in self.forbidden):
            raise ValueError("Empty output prohibition")
        canonical(self)
        return self

    @property
    def fingerprint(self) -> str:
        return digest(self)


class Suite(Strict):
    schema_version: Literal[1] = 1
    name: Text
    tasks: list[Task] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def unique(self) -> Self:
        if len({t.id for t in self.tasks}) != len(self.tasks):
            raise ValueError("Task IDs must be unique")
        return self

    def select(self, ids: list[str]) -> Suite:
        wanted = set(ids)
        if missing := wanted - {t.id for t in self.tasks}:
            raise ValueError(f"Unknown tasks: {', '.join(sorted(missing))}")
        return Suite(name=self.name, tasks=[t for t in self.tasks if not ids or t.id in wanted])


class Price(Strict):
    """USD per million ordinary, output, cached input and cache-write tokens."""

    input: Money
    output: Money
    cached: Money | None = None
    write: Money | None = None
    source: Text
    as_of: date


class AgentSpec(Strict):
    name: Id
    adapter: Id = "demo"
    model: Annotated[str, StringConstraints(pattern=r"^[\w][\w.:/-]{0,160}$")] = "reference"
    revision: Id = "1"
    prompt: str = Field(default="", max_length=16000)
    prompt_version: Id = "1"
    endpoint: str | None = None
    key_env: Annotated[str, StringConstraints(pattern=r"^[A-Z][A-Z0-9_]{1,80}$")] | None = None
    command: list[str] = Field(default_factory=list, max_length=64)
    target: str | None = Field(
        default=None, pattern=r"^[a-zA-Z_]\w*(\.[a-zA-Z_]\w*)*:[a-zA-Z_]\w*$"
    )
    price: Price | None = None
    max_output_tokens: int = Field(default=1024, ge=1, le=65536)

    @model_validator(mode="after")
    def valid(self) -> Self:
        if ".." in self.model:
            raise ValueError("Invalid model ID")
        if self.adapter == "demo" and self.model not in BUILTINS:
            raise ValueError("Unknown local demo model")
        if (self.adapter == "command") != bool(self.command):
            raise ValueError("Only command adapters require argv")
        if self.adapter == "python" and not self.target:
            raise ValueError("Python adapters need a module:function target")
        if self.adapter == "compatible" and not self.endpoint:
            raise ValueError("Supply the compatible API base URL including /v1")
        if self.adapter == "ollama" and "cloud" in self.model.lower():
            raise ValueError("Cloud models cannot use the local Ollama adapter")
        if self.endpoint:
            url = urlsplit(self.endpoint)
            local = url.hostname in {"127.0.0.1", "localhost", "::1"}
            if (
                not url.hostname
                or url.username is not None
                or url.password is not None
                or url.query
                or url.fragment
                or url.scheme not in ({"http", "https"} if local else {"https"})
                or self.adapter not in {"compatible", "ollama"}
                or (self.adapter == "ollama" and not local)
            ):
                raise ValueError(
                    "Use a trusted HTTPS compatible endpoint or loopback Ollama URL without credentials"
                )
        return self

    @property
    def network(self) -> bool:
        return self.adapter in REMOTE

    @property
    def loopback(self) -> bool:
        if self.endpoint:
            return urlsplit(self.endpoint).hostname in {"localhost", "127.0.0.1", "::1"}
        return self.adapter == "ollama"

    @classmethod
    def local(cls, profile: str = "reference", **kwargs) -> Self:
        return cls(name=profile, model=profile, **kwargs)


class Gate(Strict):
    min_success: Fraction = 0.90
    max_cost_growth: float | None = Field(default=0.30, ge=0)
    max_time_growth: float | None = Field(default=None, ge=0)
    max_drop: Fraction | None = None
    fail_on_warning: bool = False
    require_cost: bool = False


class Plan(Strict):
    suite: Suite
    agents: list[AgentSpec] = Field(
        default_factory=lambda: [AgentSpec.local()], min_length=1, max_length=32
    )
    judge: AgentSpec | None = None
    repeats: int = Field(default=1, ge=1, le=1000)
    concurrency: int = Field(default=4, ge=1, le=64)
    retries: int = Field(default=0, ge=0, le=5)
    run_usd: Money = 1
    daily_usd: Money = 2
    gate: Gate = Field(default_factory=Gate)
    weights: dict[Dimension, float] = Field(default_factory=dict)
    label: str = Field(default="", max_length=120)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if len({a.name for a in self.agents}) != len(self.agents):
            raise ValueError("Give each agent or prompt variant a distinct name")
        if self.total > 50000:
            raise ValueError("Run exceeds 50,000 cells")
        if any(w < 0 or not math.isfinite(w) or w > 1000 for w in self.weights.values()):
            raise ValueError("Weights must be finite and nonnegative")
        if self.judge and not self.judge.network:
            raise ValueError("An optional LLM judge requires a model adapter")
        return self

    @property
    def total(self) -> int:
        return len(self.suite.tasks) * len(self.agents) * self.repeats


class Usage(Strict):
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cached_tokens: int | None = Field(default=None, ge=0)
    cache_write_tokens: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if (
            self.input_tokens is not None
            and (self.cached_tokens or 0) + (self.cache_write_tokens or 0) > self.input_tokens
        ):
            raise ValueError("Cached usage exceeds input")
        return self

    @property
    def tokens(self) -> int | None:
        if self.input_tokens is None or self.output_tokens is None:
            return None
        return self.input_tokens + self.output_tokens


class Call(Strict):
    name: Id
    arguments: JsonMap = Field(default_factory=dict)


class Reply(Strict):
    output: JsonValue = None
    calls: list[Call] = Field(default_factory=list, max_length=64)
    usage: Usage = Field(default_factory=Usage)


class Turn(Strict):
    task_id: Id
    description: str
    input: JsonMap
    tools: dict[str, str]
    forbidden: list[str]
    observations: list[JsonMap] = Field(default_factory=list)
    prompt: str = ""
    turn: int = 1


class Event(Strict):
    seq: int
    at: str
    ms: float
    attempt: int
    kind: str
    data: JsonValue


class Check(Strict):
    label: str
    kind: str
    passed: bool
    dimension: Dimension
    detail: str
    weight: float
    required: bool


class Result(Strict):
    task_id: str
    task_name: str
    task_hash: str
    version: str
    category: str
    agent: str
    trial: int
    status: Status
    started_at: str
    elapsed_ms: float
    output: JsonValue = None
    checks: list[Check] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    dimensions: dict[Dimension, float | None] = Field(default_factory=dict)
    score: Fraction = 0
    usage: Usage = Field(default_factory=Usage)
    cost_usd: float | None = None
    held_usd: float = 0
    calls: int = 0
    tool_calls: int = 0
    errors: int = 0
    retries: int = 0
    reason: str | None = None
    judge: JsonMap | None = None
    snapshot: JsonMap | None = None
    outcome_hash: str = ""
