"""Objective checks produce inspectable evidence. Subjective grades never override them."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from jsonschema import Draft202012Validator

from ..core.models import Check, Dimension, Rule, Task, canonical
from ..core.workspace import Workspace
from .arithmetic import calculate

Grader = Callable[[Any, Rule, Workspace], tuple[bool, str]]


def pointer(obj: Any, path: str) -> Any:
    for raw in path.split("/")[1:]:
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(obj, list) and token.isdecimal() and str(int(token)) == token:
            obj = obj[int(token)]
        elif isinstance(obj, dict):
            obj = obj[token]
        else:
            raise KeyError("Missing path")
    return obj


def same(a: Any, b: Any) -> bool:
    if type(a) in {int, float} and type(b) in {int, float}:
        return bool(a == b)
    return canonical(a) == canonical(b)


def brief(value: Any) -> str:
    s = canonical(value)
    return s if len(s) <= 190 else s[:187] + "..."


def evaluate_rule(
    output: Any, rule: Rule, workspace: Workspace, plugins: dict[str, Grader]
) -> tuple[bool, str]:
    kind, path = rule.kind, rule.path
    actual: Any
    want: Any = rule.value
    if kind == "plugin":
        return plugins[path](output, rule, workspace)
    if kind == "tool_order":
        actual = [c.name for c in workspace.calls]
    elif kind == "tool_args":
        options = [c.arguments for c in workspace.calls if c.name == path]
        return any(
            same(a, want) for a in options
        ), f"Expected {path} {brief(want)}, saw {brief(options)}"
    elif kind == "file":
        actual = workspace.env.files[path]
    elif kind == "absent":
        return path not in workspace.env.files, f"{path} must be absent"
    elif kind == "state":
        actual = pointer(workspace.env.state, path)
    else:
        actual = pointer(output, path)
    if kind == "equals" and want is None:
        want = pointer(workspace.task.expected, path)
    if kind in {"contains", "not_contains"}:
        if not isinstance(actual, (str, list, dict)):
            return False, "Expected text, an array or an object"
        present = want in actual
        return present == (kind == "contains"), f"{kind} {brief(want)}"
    if kind in {"range", "length"}:
        if kind == "length":
            actual = len(actual)
        valid = (
            type(actual) in {int, float}
            and (rule.minimum is None or actual >= rule.minimum)
            and (rule.maximum is None or actual <= rule.maximum)
        )
        return valid, f"{brief(actual)} in [{rule.minimum}, {rule.maximum}]"
    if kind == "schema":
        err = next(Draft202012Validator(want).iter_errors(actual), None)
        return (
            err is None,
            "Valid Draft 2020-12 instance"
            if err is None
            else f"{err.json_path}: {err.validator} failed",
        )
    if kind == "unit":
        for i, case in enumerate(want):
            result = calculate(actual, case["args"])
            if not math.isclose(result, case["expected"], rel_tol=1e-10, abs_tol=1e-10):
                return False, f"Case {i + 1}: expected {case['expected']}, received {result}"
        return True, f"{len(want)} numeric unit cases passed"
    return same(actual, want), f"Expected {brief(want)}, received {brief(actual)}"


def grade(output: Any, space: Workspace, plugins: dict[str, Grader] | None = None) -> list[Check]:
    checks = []
    for r in space.task.rules:
        try:
            ok, reason = evaluate_rule(output, r, space, plugins or {})
        except (
            KeyError,
            IndexError,
            TypeError,
            ValueError,
            ArithmeticError,
            SyntaxError,
            RecursionError,
        ):
            ok, reason = False, "Missing path, invalid value or unsupported expression"
        checks.append(
            Check(
                label=r.label or f"{r.kind} {r.path}".strip(),
                kind=r.kind,
                passed=ok,
                dimension=r.dimension,
                detail=reason,
                required=r.required,
                weight=r.weight,
            )
        )
    return checks


def ratio(checks: list[Check]) -> float:
    if not checks:
        return 0
    return math.fsum(c.weight * c.passed for c in checks) / math.fsum(c.weight for c in checks)


def accepted(checks: list[Check], task: Task) -> bool:
    return (
        bool(checks)
        and all(c.passed or not c.required for c in checks)
        and ratio(checks) >= task.min_score
    )


def dimensions(
    task: Task,
    checks: list[Check],
    passed: bool,
    blocked: bool,
    elapsed_ms: float,
    cost: float | None,
    tool_calls: int,
) -> dict[Dimension, float | None]:
    result: dict[Dimension, float | None] = {
        "completion": float(passed),
        "correctness": ratio(checks),
        "adherence": float(not blocked),
        "tools": float(not blocked) if (task.allowed_tools or tool_calls) else None,
        "efficiency": max(0, 1 - elapsed_ms / 1000 / task.limits.timeout_s),
        "cost": None
        if cost is None
        else (max(0, 1 - cost / task.limits.max_usd) if task.limits.max_usd else float(cost == 0)),
        "stability": None,
    }
    for key in ("correctness", "adherence", "tools"):
        if selected := [c for c in checks if c.dimension == key]:
            result[key] = ratio(selected) if not blocked else 0
    return result


def weighted(scores: dict[Dimension, float | None], weights: dict[Dimension, float]) -> float:
    pairs = [(v, weights.get(k, 1.0)) for k, v in scores.items() if v is not None]
    denom = math.fsum(w for _, w in pairs)
    return min(1.0, math.fsum(v * w for v, w in pairs) / denom) if denom else 0
