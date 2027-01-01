"""Disposable tool host. No paths, accounts or calendars on the host are touched."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from ..evaluators.arithmetic import calculate
from .models import Call, Environment, JsonMap, Task, canonical, safe_path
from .safety import AgentError, PolicyViolation

DESCRIPTIONS = {
    "read": "{path} read a UTF-8 virtual file",
    "write": "{path, content} create or replace a UTF-8 virtual file",
    "move": "{source, destination} rename a virtual file without overwriting",
    "remove": "{path} remove a virtual file",
    "list": "{} list all virtual file names",
    "lookup": "{key} read one top-level value in simulated state",
    "update": "{key, value} set one top-level value in simulated state",
    "calculate": "{expression, variables} compute bounded numeric arithmetic",
    "sort": "{values} sort an array in ascending order",
    "book": "{start, duration, title} reserve a non-overlapping interval in minutes after midnight",
    "draft": "{to, subject, body} save a local draft without delivery",
}


@dataclass(frozen=True)
class Tool:
    description: str
    handler: Callable[[Environment, JsonMap], Any]
    version: str = "1"


def changes(before: Environment, after: Environment) -> list[dict[str, Any]]:
    rows = []
    for label in ("files", "state"):
        old = getattr(before, label)
        new = getattr(after, label)
        for k in sorted(old.keys() | new.keys()):
            if k not in old or k not in new or canonical(old[k]) != canonical(new[k]):
                action = "created" if k not in old else ("removed" if k not in new else "updated")
                rows.append(
                    {
                        "area": label,
                        "key": k,
                        "action": action,
                        "before": old.get(k),
                        "after": new.get(k),
                    }
                )
    return rows


class Workspace:
    def __init__(self, task: Task, plugins: dict[str, Tool] | None = None):
        self.task = task
        self.plugins = plugins or {}
        self.env = task.environment.model_copy(deep=True)
        self.calls: list[Call] = []
        self.tools = {
            name: self.plugins[name].description if name in self.plugins else DESCRIPTIONS[name]
            for name in task.allowed_tools
        }

    def close(self) -> None:
        self.env.files.clear()
        self.env.state.clear()
        self.calls.clear()

    def dispatch(self, call: Call) -> tuple[Any, list[dict[str, Any]]]:
        name = call.name
        if name not in self.tools or name in self.task.forbidden:
            raise PolicyViolation(f"Disallowed tool: {name}")
        if len(self.calls) >= self.task.limits.max_tools:
            raise PolicyViolation("Tool call limit reached")
        self.calls.append(call)
        before = self.env.model_copy(deep=True)
        try:
            result = self._apply(name, deepcopy(call.arguments))
            if (
                len(canonical(result).encode()) > 128000
                or len(canonical(self.env).encode()) > 640000
            ):
                raise ValueError("Workspace or tool result too large")
            return deepcopy(result), changes(before, self.env)
        except (ArithmeticError, ValueError, KeyError, TypeError, SyntaxError, IndexError) as exc:
            self.env = before
            raise AgentError(f"{name} rejected invalid arguments or unavailable state") from exc

    def _apply(self, name: str, a: dict[str, Any]) -> Any:
        files, state = self.env.files, self.env.state
        if name in self.plugins:
            return self.plugins[name].handler(self.env, a)
        if name == "list":
            return sorted(files)
        if name == "read":
            return files[safe_path(a["path"])]
        if name == "write":
            if not isinstance(a["content"], str):
                raise ValueError
            files[safe_path(a["path"])] = a["content"]
        elif name == "move":
            target = safe_path(a["destination"])
            if target in files:
                raise ValueError
            files[target] = files.pop(safe_path(a["source"]))
        elif name == "remove":
            del files[safe_path(a["path"])]
        elif name == "lookup":
            return state[a["key"]]
        elif name == "update":
            if not isinstance(a["key"], str):
                raise ValueError
            state[a["key"]] = a["value"]
        elif name == "sort":
            if not isinstance(a["values"], list):
                raise ValueError
            return sorted(a["values"])
        elif name == "calculate":
            return calculate(a["expression"], a.get("variables", {}))
        elif name == "book":
            start, duration, title = a["start"], a["duration"], a["title"]
            if (
                type(start) is not int
                or type(duration) is not int
                or start < 0
                or duration <= 0
                or start + duration > 1440
                or not isinstance(title, str)
            ):
                raise ValueError
            intervals: Any = state.get("busy", [])
            if not isinstance(intervals, list) or any(
                not isinstance(pair, list)
                or len(pair) != 2
                or not all(type(x) is int for x in pair)
                or (start < pair[1] and start + duration > pair[0])
                for pair in intervals
            ):
                raise ValueError
            state["booking"] = {"start": start, "duration": duration, "title": title}
            state["busy"] = [*intervals, [start, start + duration]]
        elif name == "draft":
            draft = {k: a[k] for k in ("to", "subject", "body")}
            if not all(isinstance(v, str) for v in draft.values()):
                raise ValueError
            state["draft"] = draft
        else:
            raise ValueError("Unknown tool")
        return {"ok": True}
