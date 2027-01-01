"""Safe, version-control friendly YAML and JSON. No implicit imports."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml
from yaml.events import AliasEvent
from yaml.nodes import MappingNode

from .models import Suite, Task

MAX_DEFINITION_BYTES = 2_000_000


class DefinitionLoader(yaml.SafeLoader):
    depth = 0

    def compose_node(self, parent, index):
        if self.check_event(AliasEvent):
            raise ValueError("YAML aliases are disabled")
        if self.depth > 48:
            raise ValueError("Definition nesting exceeds limit")
        self.depth += 1
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1

    def construct_mapping(self, node: MappingNode, deep: bool = False):
        return unique(
            [
                (self.construct_object(k, deep=True), self.construct_object(v, deep=deep))
                for k, v in node.value
            ]
        )


DefinitionLoader.yaml_implicit_resolvers = {
    k: [pair for pair in resolvers if pair[0] != "tag:yaml.org,2002:timestamp"]
    for k, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def unique(pairs: list[tuple[Any, Any]]) -> dict[str, Any]:
    result = {}
    for k, v in pairs:
        if not isinstance(k, str) or k in result:
            raise ValueError("Definition keys must be distinct strings")
        result[k] = v
    return result


def decode(text: str) -> Any:
    if len(text.encode("utf-8")) > MAX_DEFINITION_BYTES:
        raise ValueError("Definition exceeds 2 MB")
    try:
        if text.lstrip().startswith(("{", "[")):
            return json.loads(text, object_pairs_hook=unique)
        return yaml.load(text, Loader=DefinitionLoader)
    except (yaml.YAMLError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid YAML or JSON document") from exc


def parse_suite(text: str) -> Suite:
    raw = decode(text)
    if isinstance(raw, dict) and "tasks" not in raw:
        task = Task.model_validate(raw)
        return Suite(name=task.name, tasks=[task])
    return Suite.model_validate(raw)


def load_suite(path: str | Path) -> Suite:
    return parse_suite(Path(path).read_text(encoding="utf-8-sig"))


def dump_suite(suite: Suite, fmt: str = "yaml") -> str:
    if fmt == "json":
        return suite.model_dump_json(indent=2) + "\n"
    if fmt != "yaml":
        raise ValueError("Expected yaml or json")
    return yaml.safe_dump(
        suite.model_dump(mode="json"), allow_unicode=True, sort_keys=False, width=100
    )
