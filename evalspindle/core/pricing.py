"""Offline, dated price cards and conservative, opt-in preflight quotes."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_CEILING, Decimal
from typing import Any

from .. import __version__
from .models import TURN_PROTOCOL, AgentSpec, Plan, Price, Usage, digest
from .safety import PolicyViolation

AS_OF = date(2027, 1, 1)
OPENAI = Price(
    input=0.10,
    output=0.50,
    cached=0.01,
    write=0.25,
    source="https://developers.openai.com/api/docs/pricing/",
    as_of=AS_OF,
)
PRICES = {
    ("openai", "gpt-6-luna"): OPENAI,
    ("openai-agents", "gpt-6-luna"): OPENAI,
    ("anthropic", "claude-haiku-4-5"): Price(
        input=1,
        output=5,
        cached=0.10,
        write=2,
        source="https://platform.claude.com/docs/en/about-claude/pricing",
        as_of=AS_OF,
    ),
    ("gemini", "gemini-3.5-flash-lite"): Price(
        input=0.30,
        output=2.50,
        cached=0.03,
        source="https://ai.google.dev/gemini-api/docs/pricing#gemini-3.5-flash-lite",
        as_of=AS_OF,
    ),
}
LOCAL = Price(
    input=0, output=0, cached=0, write=0, source="Local execution · API fees only", as_of=AS_OF
)
NANO = 1_000_000_000


def units(usd: float) -> int:
    return int(Decimal(str(usd)) * NANO)


def price(agent: AgentSpec) -> Price | None:
    if agent.adapter in {"demo", "ollama"}:
        return LOCAL
    return agent.price or PRICES.get((agent.adapter, agent.model))


def rates(card: Price) -> list[float]:
    return [card.input, card.output, card.cached or 0, card.write or 0]


def estimate(card: Price | None, usage: Usage) -> int | None:
    if not card:
        return None
    if not max(rates(card)):
        return 0
    if usage.input_tokens is None or usage.output_tokens is None:
        return None
    cached = usage.cached_tokens or 0
    written = usage.cache_write_tokens or 0
    if (cached and card.cached is None) or (written and card.write is None):
        return None
    regular = usage.input_tokens - cached - written
    total = sum(
        Decimal(str(amount)) * count
        for amount, count in (
            (card.input, regular),
            (card.output, usage.output_tokens),
            (card.cached or 0, cached),
            (card.write or 0, written),
        )
    )
    return int((Decimal(total) * 1000).to_integral_value(rounding=ROUND_CEILING))


def reserve_amount(card: Price, n_input: int, n_output: int) -> int:
    in_rate = max(card.input, card.cached or 0, card.write or 0)
    value = (Decimal(str(in_rate)) * n_input + Decimal(str(card.output)) * n_output) * 1000
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def quote(plan: Plan, extensions: dict[str, str] | None = None) -> dict[str, Any]:
    specs = [*plan.agents, *([plan.judge] if plan.judge else [])]
    network = any(a.network for a in specs)
    cards = []
    unmetered = []
    for a in specs:
        card = price(a)
        if a.network and (not card or (not a.loopback and not max(rates(card)))):
            raise PolicyViolation(
                f"Provide a positive dated price card for {a.name} before requesting a quote"
            )
        if card is None:
            unmetered.append(a.name)
        cards.append(
            {
                "agent": a.name,
                "adapter": a.adapter,
                "model": a.model,
                "endpoint": a.endpoint
                or ("http://127.0.0.1:11434" if a.adapter == "ollama" else None),
                "key_env": a.key_env,
                "role": "judge" if a is plan.judge else "agent",
                "price": card.model_dump(mode="json") if card else None,
            }
        )
    identity = digest(
        {
            "version": __version__,
            "turn_protocol": TURN_PROTOCOL,
            "plan": plan.model_dump(mode="json"),
            "cards": cards,
            "plugins": extensions or {},
        }
    )
    high = Decimal(0)
    for agent in plan.agents:
        candidate = [price(agent)]
        if plan.judge:
            candidate.append(price(plan.judge))
        max_rate = max((max(rates(c)) for c in candidate if c), default=0)
        for task in plan.suite.tasks:
            high += (
                min(
                    Decimal(str(task.limits.max_usd)),
                    Decimal(str(max_rate)) * task.limits.max_tokens / 1_000_000,
                )
                * plan.repeats
            )
    return {
        "signature": identity,
        "approval": identity[:16] if network else None,
        "requires_approval": network,
        "cells": plan.total,
        "price_cards": cards,
        "estimated_ceiling_usd": float(
            min(high, Decimal(str(plan.run_usd)), Decimal(str(plan.daily_usd)))
        ),
        "run_limit_usd": plan.run_usd,
        "daily_limit_usd": plan.daily_usd,
        "unmetered": unmetered,
        "currency": "USD",
        "basis": "Upper estimate for metered text calls. Includes repeats, shared retry and judge limits. "
        "Excludes tax, energy, unmetered code and account surcharges. Missing cache detail uses the ordinary input rate.",
    }
