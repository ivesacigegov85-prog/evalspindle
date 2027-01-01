"""Read-only, synthetic benchmark pack distributed with the Python wheel."""

from functools import lru_cache
from pathlib import Path

from ..core.definitions import load_suite
from ..core.models import Suite


@lru_cache(maxsize=1)
def _all() -> Suite:
    files = sorted(Path(__file__).with_name("tasks").glob("*.yaml"))
    return Suite(name="Core 36", tasks=[t for f in files for t in load_suite(f).tasks])


def builtin(name: str = "core") -> Suite:
    suite = _all().model_copy(deep=True)
    if name in {"core", "all"}:
        return suite
    if name == "starter":
        return Suite(name="Starter 10", tasks=suite.tasks[::4] + [suite.tasks[-1]])
    if tasks := [t for t in suite.tasks if t.category == name]:
        return Suite(name=name.title(), tasks=tasks)
    if name in {t.id for t in suite.tasks}:
        return suite.select([name])
    raise ValueError(f"Unknown built-in suite or task: {name}")


def catalog() -> list[dict]:
    return [
        {
            "id": name,
            "name": suite.name,
            "count": len(suite.tasks),
            "categories": sorted({t.category for t in suite.tasks}),
        }
        for name in ["core", "starter", *dict.fromkeys(t.category for t in _all().tasks)]
        if (suite := builtin(name))
    ]
