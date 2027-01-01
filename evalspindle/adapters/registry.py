"""Explicit extension registration. Installing a distribution never activates it."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from importlib.metadata import entry_points

from ..core.models import REMOTE, AgentSpec, Plan, Reply, Turn
from ..core.workspace import DESCRIPTIONS, Tool
from ..evaluators.checks import Grader
from .demo import demo
from .process import local_process
from .providers import Provider

Adapter = Callable[[Turn, AgentSpec, int], Awaitable[Reply]]


class Registry:
    def __init__(self, provider: Provider | None = None):
        self.adapters: dict[str, Adapter] = {
            "demo": demo,
            "command": local_process,
            "python": local_process,
        }
        transport = provider or Provider()
        self.adapters.update({name: transport for name in REMOTE})
        self.graders: dict[str, Grader] = {}
        self.tools: dict[str, Tool] = {}
        self.versions: dict[str, str] = {}

    def _record(self, kind: str, name: str, version: str, existing: object) -> None:
        if not name or not version or existing:
            raise ValueError("Extension name and version must be present and unique")
        self.versions[kind + "." + name] = version

    def adapter(self, name: str, fn: Adapter, *, version: str) -> None:
        self._record("adapter", name, version, name in self.adapters)
        self.adapters[name] = fn

    def grader(self, name: str, fn: Grader, *, version: str) -> None:
        self._record("grader", name, version, name in self.graders)
        self.graders[name] = fn

    def tool(self, name: str, tool: Tool) -> None:
        self._record("tool", name, tool.version, name in DESCRIPTIONS or name in self.tools)
        self.tools[name] = tool

    def load(self, name: str) -> None:
        candidates = list(entry_points(group="evalspindle.plugins", name=name))
        if len(candidates) != 1:
            raise ValueError(f"Expected exactly one installed plugin named {name}")
        candidates[0].load()(self)

    def validate(self, plan: Plan) -> None:
        for agent in [*plan.agents, plan.judge]:
            if agent and agent.adapter not in self.adapters:
                raise ValueError(f"Unknown adapter: {agent.adapter}")
        for task in plan.suite.tasks:
            for tool in task.allowed_tools:
                if tool not in DESCRIPTIONS and tool not in self.tools:
                    raise ValueError(f"Unregistered tool: {tool}")
            for rule in task.rules:
                if rule.kind == "plugin" and rule.path not in self.graders:
                    raise ValueError(f"Unregistered grader: {rule.path}")
