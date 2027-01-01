"""Interpret a tiny numeric expression language. No eval, exec, imports or attribute lookup."""

import ast
import math
import operator
from collections.abc import Callable
from typing import Any

BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}
FUNCTIONS: dict[str, Callable[..., Any]] = {"min": min, "max": max, "abs": abs, "round": round}


def number(value: Any) -> int | float:
    if type(value) not in {int, float} or abs(value) > 10**15 or not math.isfinite(value):
        raise ValueError("Numeric value out of range")
    return value


def calculate(source: str, variables: dict[str, Any]) -> int | float:
    if not isinstance(source, str) or len(source) > 500:
        raise ValueError("Expected up to 500 characters of arithmetic")
    tree = ast.parse(source.strip(), mode="exec")
    if len(list(ast.walk(tree))) > 90 or len(tree.body) != 1:
        raise ValueError("Expected a single expression or function")
    stmt = tree.body[0]
    if isinstance(stmt, ast.FunctionDef):
        if (
            len(stmt.body) != 1
            or not isinstance(stmt.body[0], ast.Return)
            or stmt.decorator_list
            or stmt.args.defaults
            or stmt.args.vararg
            or stmt.args.kwarg
            or stmt.args.kwonlyargs
            or stmt.args.posonlyargs
            or stmt.returns
            or stmt.name != "solve"
            or sorted(arg.arg for arg in stmt.args.args) != sorted(variables)
            or any(arg.annotation for arg in stmt.args.args)
        ):
            raise ValueError("Expected def solve(...) with one return")
        root = stmt.body[0].value
    elif isinstance(stmt, ast.Expr):
        root = stmt.value
    else:
        raise ValueError("Unsupported statement")

    def visit(node: ast.AST | None) -> int | float:
        if isinstance(node, ast.Constant):
            return number(node.value)
        if isinstance(node, ast.Name) and node.id in variables:
            return number(variables[node.id])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            return number(visit(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1))
        if isinstance(node, ast.BinOp) and type(node.op) in BINARY:
            return number(BINARY[type(node.op)](visit(node.left), visit(node.right)))
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in FUNCTIONS
            and not node.keywords
            and 1 <= len(node.args) <= 10
        ):
            args = [visit(arg) for arg in node.args]
            if node.func.id == "round" and len(args) > 1 and abs(args[1]) > 12:
                raise ValueError("Excessive precision")
            return number(FUNCTIONS[node.func.id](*args))
        raise ValueError("Unsupported expression")

    return visit(root)
