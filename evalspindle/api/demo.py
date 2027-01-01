"""Populate a new workspace by actually executing the local pack."""

from ..benchmarks.catalog import builtin
from ..core.models import AgentSpec, Plan
from ..runners.engine import Engine
from ..storage.database import Store


def seed(store: Store) -> None:
    if store.recent(1):
        return
    engine = Engine(store)
    for title, pack, profiles, repeats in [
        ("Initial baseline", "core", ["legacy"], 1),
        ("Extraction accuracy", "extraction", ["quick", "reference"], 2),
        ("File organization", "files", ["legacy"], 2),
        ("Tool selection", "tools", ["quick"], 2),
        ("Table processing", "tables", ["quick", "reference"], 1),
        ("Dependency planning", "planning", ["legacy", "reference"], 2),
        ("Order lifecycle", "orders", ["reference"], 2),
        ("Case normalization", "starter", ["legacy", "quick"], 1),
        ("Function repair", "repair", ["reference"], 3),
        ("Core regression", "core", ["quick", "reference"], 2),
    ]:
        agents = [AgentSpec.local(p) for p in profiles]
        if title == "Case normalization":
            agents = [
                AgentSpec(
                    name="case-v1", model="quick", prompt="Preserve case", prompt_version="1"
                ),
                AgentSpec(
                    name="case-v2", model="quick", prompt="Normalize case", prompt_version="2"
                ),
            ]
        engine.run(Plan(label=title, suite=builtin(pack), agents=agents, repeats=repeats))
