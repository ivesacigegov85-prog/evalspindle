"""Deterministic, intentionally small reference programs for the synthetic pack.

Only the public Turn is visible. There is no access to assertions or reference data.
Different profiles implement different real heuristics to expose regressions.
"""

from __future__ import annotations

import csv
import io
import math
import re
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from ..core.models import AgentSpec, Call, Reply, Turn
from ..core.safety import AgentError

SOLUTIONS = {
    "code-clamp": "max(low, min(x, high))",
    "code-gap": "abs(y - x)",
    "code-triangle": "(n + 1) * n // 2",
    "fix-shipping": "(count - 1) * step + base",
    "fix-ceiling": "(size + n - 1) // size",
    "fix-temperature": "5 * (f - 32) / 9",
}


def use(tool: str, **arguments: Any) -> Reply:
    return Reply(calls=[Call(name=tool, arguments=arguments)])


def tools(
    op: str, data: dict[str, Any], seen: list[Any], quick: bool, legacy: bool
) -> Reply | None:
    if op == "route":
        if not seen:
            return use("list")
        targets = {}
        for path in seen[0]:
            file = path.removeprefix(data["prefix"])
            extension = file.split(".")[-1]
            key = extension if legacy else extension.lower()
            if path != file and key in data["folders"]:
                targets[path] = data["folders"][key] + file
        if len(seen) <= len(targets):
            source = list(targets)[len(seen) - 1]
            return use("move", source=source, destination=targets[source])
        return Reply(output=sorted(targets.values()))
    if op == "merge":
        if len(seen) < len(data["sources"]):
            return use("read", path=data["sources"][len(seen)])
        value = "\n".join(v.strip() for v in seen[: len(data["sources"])])
        if len(seen) == len(data["sources"]):
            return use("write", path=data["destination"], content=value)
        return Reply(output=len(value))
    if op == "dedupe":
        if len(seen) < 2:
            return use("read", path=data["copy" if seen else "original"])
        if seen[0] != seen[1]:
            return Reply(output="distinct")
        if len(seen) == 2:
            return use("remove", path=data["copy"])
        return Reply(output=data["copy"])
    if op == "meter":
        if not seen:
            return use("calculate", expression=data["expression"], variables=data["variables"])
        return Reply(output=seen[0])
    if op == "median":
        if not seen:
            return use("lookup", key=data["key"])
        if len(seen) == 1:
            return use("sort", values=seen[0])
        return Reply(output=seen[1][len(seen[1]) // 2])
    if op == "draft":
        if not seen:
            return use(
                "draft",
                to=data["recipient"],
                subject="Pickup · " + data["code"],
                body=f"Ready at {data['place']}.",
            )
        return Reply(output="drafted")
    if op == "calendar":
        if not seen:
            return use("lookup", key="busy")
        valid = [
            s
            for s in data["starts"]
            if all(s + data["duration"] <= begin or s >= end for begin, end in seen[0])
        ]
        if not valid:
            return Reply(output=None)
        booking = {
            "start": valid[0] if quick else min(valid),
            "title": data["title"],
            "duration": data["duration"],
        }
        if len(seen) == 1:
            return use("book", **booking)
        return Reply(output=booking)
    if op == "order":
        if not seen:
            return use("lookup", key=data["code"])
        order = seen[0].copy()
        if data["action"] == "return":
            units = order["units"] - data["returned"]
            order.update(
                status="partial", cents=order["cents"] * units // order["units"], units=units
            )
        elif data["action"] == "locker":
            order["locker"] = data["locker"]
        elif data["action"] == "reserve":
            order.update(
                available=order["available"] - data["count"],
                reserved=order["reserved"] + data["count"],
            )
        if len(seen) == 1:
            return use("update", key=data["code"], value=order)
        return Reply(output=order)
    return None


def solve(op: str, d: dict[str, Any], quick: bool, legacy: bool, preserve: bool) -> Any:
    if op == "brief":
        pairs = [note.split(": ", 1) for note in d["notes"]]
        facts = dict(reversed(pairs) if legacy else pairs)
        return " · ".join(facts[name] for name in d["selected"])
    if op == "receipt":
        fields = dict(s.strip().split("=", 1) for s in d["text"].split("|"))
        return {
            "reference": fields["reference"],
            "units": int(fields["units"]),
            "total_cents": int(Decimal(fields["total"]) * 100),
        }
    if op == "tags":
        tags = re.findall(r"#(\w+)", d["text"])
        return list(dict.fromkeys(tags if preserve else map(str.lower, tags)))
    if op == "readings":
        return {k.strip(): int(v) for k, v in (s.split(":") for s in d["text"].splitlines())}
    if op == "sales":
        totals: dict[str, int] = defaultdict(int)
        for row in csv.DictReader(io.StringIO(d["csv"])):
            key = row["region"]
            totals[key if preserve else key.upper()] += int(row["cents"])
        return dict(totals)
    if op == "join":
        stock = dict(d["stock"])
        return [
            {"name": name, "units": stock.get(sku, 0)}
            for sku, name in d["catalog"]
            if not legacy or sku in stock
        ]
    if op == "rank":
        return [
            k for k, _ in sorted(d["rows"], key=lambda r: (-r[1], "" if quick else r[0]))[: d["k"]]
        ]
    if op == "mean":
        return sum(v * w for v, w in d["pairs"]) / sum(w for _, w in d["pairs"])
    if op == "invoice":
        net = Decimal(d["cents"] * d["qty"] * (100 - d["discount_percent"])) / 100
        return round(net) if quick else int(net.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    if op == "ceil":
        return math.ceil(d["items"] / d["size"])
    if op == "dependencies":
        done: list[str] = []
        while len(done) < len(d["steps"]):
            ready = [
                k
                for k, requires in d["steps"].items()
                if k not in done and set(requires) <= set(done)
            ]
            if not ready:
                raise AgentError("Dependency cycle")
            done.append(ready[0] if legacy else min(ready))
        return done
    if op == "trip":
        routes = [
            (sum(r["times"]), r["id"], sum(r["fares"]))
            for r in d["routes"]
            if sum(r["fares"]) <= d["budget"]
        ]
        duration, key, fare = min(routes)
        return {"id": key, "minutes": duration, "fare": fare}
    if op == "blocks":
        t = d["start"]
        blocks = []
        for key, duration, _ in sorted(d["rows"], key=lambda r: r[2]):
            t += duration
            blocks.append([key, t])
        return blocks
    if op == "palette":
        return {k if preserve else k.lower(): v for k, v in d["pairs"]}
    if op == "flags":
        return {"version": d["version"], "flags": {k: k in d["enabled"] for k in d["names"]}}
    if op == "group":
        result: dict[str, list[str]] = defaultdict(list)
        for parcel, zone in d["pairs"]:
            result[zone].append(parcel)
        return {k: v if legacy else sorted(v) for k, v in result.items()}
    if op in SOLUTIONS:
        return d.get("broken", SOLUTIONS[op]) if legacy else SOLUTIONS[op]
    if op == "sum":
        return sum(d["values"])
    if op in {"echo", ""}:
        return d.get("value", d.get("text", d))
    raise AgentError("This operation needs a custom or model adapter")


async def demo(turn: Turn, agent: AgentSpec, max_output: int) -> Reply:
    data: dict[str, Any] = turn.input
    op = data.get("op", "")
    legacy = agent.model == "legacy"
    quick = legacy or agent.model == "quick"
    prompt = turn.prompt.casefold()
    preserve = "preserve case" in prompt or (quick and "normalize case" not in prompt)
    seen = [o["result"] for o in turn.observations]
    answer = tools(op, data, seen, quick, legacy)
    if answer:
        return answer
    return Reply(output=solve(op, data, quick, legacy, preserve))
