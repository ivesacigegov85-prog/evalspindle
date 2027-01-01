"""Resolve version-controlled inputs before any adapter or network dispatch."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..benchmarks.catalog import builtin
from ..core.definitions import decode, load_suite
from ..core.models import BUILTINS, AgentSpec, Plan, Suite
from ..core.report import Report
from ..storage.database import Store


def resolve_suite(name: str, base: Path | None = None) -> Suite:
    path = (base or Path.cwd()) / name
    return (
        load_suite(path)
        if path.suffix.lower() in {".yaml", ".yml", ".json"} or path.is_file()
        else builtin(name)
    )


def resolve_agent(label: str) -> AgentSpec:
    if label in BUILTINS:
        return AgentSpec.local(label)
    if ":" not in label:
        raise ValueError("Use a local profile or adapter:model")
    adapter, model = label.split(":", 1)
    return AgentSpec(name=adapter, adapter=adapter, model=model)


def resolve_plan(
    name: str | None,
    config: Path | None,
    agents: list[str] | None,
    ids: list[str] | None,
    options: dict[str, Any],
    limits: dict[str, Any],
    gates: dict[str, Any],
) -> Plan:
    values = {}
    if config:
        values = decode(config.read_text(encoding="utf-8-sig"))
        if not isinstance(values, dict):
            raise ValueError("A plan file must be an object")
    selected = name or values.get("suite", "starter")
    if isinstance(selected, str):
        suite = resolve_suite(selected, config.parent if config and not name else None)
    else:
        suite = Suite.model_validate(selected)
    if ids:
        suite = suite.select(ids)
    values["suite"] = suite.model_dump(mode="json")
    for row in values["suite"]["tasks"]:
        row["limits"].update({k: v for k, v in limits.items() if v is not None})
    if agents:
        values["agents"] = [resolve_agent(agent) for agent in agents]
    values.update({k: v for k, v in options.items() if v is not None})
    if not isinstance(values.setdefault("gate", {}), dict):
        raise ValueError("Gate must be a configuration object")
    values["gate"].update({k: v for k, v in gates.items() if v is not None})
    return Plan.model_validate(values)


def read_report(store: Store, ref: str) -> Report:
    if ref.endswith(".json"):
        return Report.model_validate_json(Path(ref).read_bytes())
    return Report.read(store, ref)
