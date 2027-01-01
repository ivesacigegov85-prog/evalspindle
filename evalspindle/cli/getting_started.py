"""Small, offline entry points. Neither command opens the user's workspace."""

from __future__ import annotations

import re
import sqlite3
import sys
from contextlib import closing
from importlib.util import find_spec
from pathlib import Path

import yaml

from .. import __version__
from ..benchmarks.catalog import builtin
from ..core.definitions import parse_suite

ASSETS = Path(__file__).resolve().parents[1] / "static"


def studio_assets(root: Path) -> bool:
    """A source checkout may have the server dependencies but no built UI."""
    try:
        page = (root / "index.html").read_text(encoding="utf-8")
        files = re.findall(r'(?:src|href)="/(assets/[\w.-]+\.(?:js|css))"', page)
        return {Path(file).suffix for file in files} == {".js", ".css"} and all(
            (root / file).is_file() and (root / file).stat().st_size for file in files
        )
    except (OSError, UnicodeError):
        return False


def diagnostics(require_studio: bool = False) -> dict:
    """Report capabilities only. Do not import plugins or read connection settings."""
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE test (n INTEGER)")
            db.execute("INSERT INTO test VALUES (1)")
            sqlite = db.execute("SELECT n FROM test").fetchone() == (1,)
    except sqlite3.Error:
        sqlite = False
    try:
        tasks = len(builtin("starter").tasks)
    except (ValueError, OSError, LookupError):
        tasks = 0
    server = all(find_spec(name) is not None for name in ("fastapi", "uvicorn"))
    assets = studio_assets(ASSETS)
    return {
        "version": __version__,
        "python": ".".join(map(str, sys.version_info[:3])),
        "sqlite": sqlite,
        "starter_tasks": tasks,
        "web_packages": server,
        "studio_assets": assets,
        "postgres_driver": find_spec("psycopg") is not None,
        "agents_sdk": find_spec("agents") is not None,
        "ok": sqlite and tasks == 10 and (not require_studio or (server and assets)),
    }


def starter_suite() -> str:
    # The expected counts are independent fixtures, never calculated by the agent.
    rows = []
    for task, readings, expected in (
        ("below", [14, 17, 19], 0),
        ("above", [18, 21, 22], 2),
        ("boundary", [18, 20, 20, 22], 3),
    ):
        rows.append(
            {
                "id": task,
                "version": "1",
                "name": f"Alert count · {task}",
                "category": "monitoring",
                "description": "Count readings at or above the threshold. Return one integer.",
                "input": {"threshold": 20, "readings": readings},
                "allowed_tools": [],
                "forbidden": ["send", "purchase", "remove"],
                "expected": expected,
                "limits": {"max_calls": 1, "max_tools": 0, "max_usd": 0},
                "rules": [
                    {"kind": "equals", "label": "Correct alert count"},
                    {"kind": "schema", "value": {"type": "integer"}, "label": "Integer response"},
                ],
            }
        )
    return yaml.safe_dump(
        {"name": "Alert counter", "tasks": rows}, sort_keys=False, allow_unicode=True
    )


PLAN = """label: Alert counter
suite: checks.yaml
agents:
  - name: counter
    adapter: python
    target: alert_agent:respond
    model: local-python
    revision: '1'
concurrency: 2
run_usd: 0
daily_usd: 0
gate:
  min_success: 1
"""

AGENT = '''"""A trusted local agent. Edit this function or replace it with your own."""


def respond(turn):
    data = turn["input"]
    alerts = sum(value > data["threshold"] for value in data["readings"])
    return {"output": alerts}
'''

GUIDE = """# Test your first agent

These synthetic cases are safe to run offline. Run commands from this folder so the
Python worker can import `alert_agent.py`. Trusted Python adapters can execute code
with your operating system permissions. Inspect an unfamiliar project before running it.

```sh
evalspindle validate checks.yaml
evalspindle run -c plan.yaml -o artifacts/before
```

The second command should exit 1. Open `artifacts/before/report.html` and find the
failed boundary case. Two readings equal the threshold. Change `>` to `>=` in
`alert_agent.py`, bump `revision` in `plan.yaml` to `'2'` and leave the tests untouched.

```sh
evalspindle run -c plan.yaml --baseline artifacts/before/report.json -o artifacts/after
evalspindle verify artifacts/after --baseline artifacts/before/report.json
evalspindle analyze artifacts/before/report.json artifacts/after/report.json
```

The new run should pass all three cases. Add a case with an empty readings list.
Keep the agent and definitions in version control. Review evidence before sharing it.
"""


def initialize(destination: Path) -> None:
    """Require a new directory. Exclusive creation avoids overwriting a previous project."""
    suite = starter_suite()
    parse_suite(suite)
    files = {
        "checks.yaml": suite,
        "plan.yaml": PLAN,
        "alert_agent.py": AGENT,
        "README.md": GUIDE,
        ".gitignore": ".evalspindle/\nartifacts/\n__pycache__/\n.env\n.venv/\n",
    }
    try:
        destination.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise ValueError("Destination exists. Choose a new folder. No files were changed.") from exc
    for name, text in files.items():
        with (destination / name).open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
