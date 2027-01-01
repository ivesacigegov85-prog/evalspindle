"""A shareable, trace-free summary for a review. Identifiers are still visible."""

from __future__ import annotations

from ..core.analysis import Analysis
from ..core.divergence import EventPointer, Loss
from .export import md_table, md_text, money, ms, pct

REASONS = {
    "quality_gate": "The candidate did not meet the comparison policy.",
    "monthly_cap": "The candidate exceeds the scenario cap.",
    "unknown_spend": "The candidate lacks a complete cost estimate for the cap.",
    "incomplete_baseline": "Some baseline tasks changed or disappeared.",
    "unsettled_spend": "The candidate has outstanding reservations.",
    "same_selection": "Both sides refer to the same run and agent.",
}
TRADEOFFS = {
    "unknown": "The cost and quality comparison is unavailable.",
    "equal": "Both sides have the same observed success rate and mean cost.",
    "baseline": "The baseline is at least as good on both measures and better on one or both.",
    "candidate": "The candidate is at least as good on both measures and better on one or both.",
    "tradeoff": "The higher observed success rate also costs more per trial.",
}


def points(delta: float | None) -> str:
    return "N/A" if delta is None else f"{100 * delta:+.2f} pp"


def _difference(loss: Loss) -> str:
    def describe(pointer: EventPointer | None) -> str:
        return f"{pointer.kind} #{pointer.seq}" if pointer else "end"

    diff = loss.difference
    if diff is None:
        return "No observed difference"
    return f"A{loss.baseline_trial} {describe(diff.baseline)} → B{loss.trial} {describe(diff.candidate)}"


def decision_markdown(item: Analysis) -> str:
    sides = [item.baseline, item.candidate]
    rows = [
        ["Run", *[s.run_id for s in sides]],
        ["Agent", *[s.agent for s in sides]],
        ["Repeats per task", *[str(s.repeats) for s in sides]],
        ["Paired trials", *[str(s.trials) for s in sides]],
        ["Success", *[pct(s.success) for s in sides]],
        ["Output agreement", *[pct(s.agreement) for s in sides]],
        ["Mean time", *[ms(s.mean_ms) for s in sides]],
        ["Mean cost (USD)", *[money(s.mean_usd) for s in sides]],
        ["Unpriced trials", *[str(s.unknown_costs) for s in sides]],
        ["Holds (USD)", *[money(s.held_usd) for s in sides]],
    ]
    volume = item.scenario.monthly_trials
    if volume is not None:
        rows.append([f"USD / {volume:,} trials per month", *[money(s.monthly_usd) for s in sides]])
    lines = [
        f"# EvalSpindle · {item.decision.upper()}",
        "",
        *[f"- {REASONS[reason]}" for reason in item.reasons],
        "",
        f"**{item.matched} matched tasks** · {pct(item.coverage)} baseline coverage · "
        f"{points(item.delta)} success change",
        "",
        f"{len(item.improvements)} improved · {item.ties} unchanged · {len(item.regressions)} regressed",
        "",
        md_table(["Matched set", "Baseline", "Candidate"], rows),
        "",
        TRADEOFFS[item.tradeoff],
        "",
    ]
    if "unsettled_spend" in item.reasons and not item.candidate.held_usd:
        lines.extend(["The candidate has reservations outside the matched tasks shown above.", ""])
    if volume is not None:
        if item.scenario.monthly_cap_usd is not None:
            lines.append(f"Monthly cap of {money(item.scenario.monthly_cap_usd)} USD.")
        lines.extend(
            [
                "The scenario assumes the same mix of matched tasks, price cards and usage. "
                "It excludes infrastructure and taxes. See the original reports for dated pricing.",
                "",
            ]
        )
    if item.interval:
        low, high = points(item.interval.lower), points(item.interval.upper)
        lines.extend(
            [
                f"The middle 95% of paired task bootstrap estimates spans **{low} to {high}** "
                f"({item.interval.resamples:,} resamples, seed {item.interval.seed}).",
                "This describes sensitivity to task selection. It cannot predict future performance or isolate causes.",
            ]
        )
    else:
        lines.append(f"The task mix interval requires at least {item.minimum_tasks} matched tasks.")
    if item.regressions:
        lines.extend(
            [
                "",
                "## Regressions",
                "",
                md_table(
                    [
                        "Task",
                        "Change",
                        "First failed repeat",
                        "Status",
                        "First difference",
                        "Failed checks across repeats",
                    ],
                    [
                        [
                            loss.task_id,
                            points(loss.delta),
                            str(loss.trial),
                            loss.status,
                            _difference(loss),
                            ", ".join(loss.failed_kinds) or "—",
                        ]
                        for loss in item.regressions
                    ],
                ),
            ]
        )
    lines.extend(["", "## Scope and policy", ""])
    for label, fields in (
        ("Changed settings", item.changed_settings),
        ("Changed tasks", item.changed),
        ("Removed tasks", item.removed),
        ("Added tasks", item.added),
        ("Improved tasks", item.improvements),
    ):
        if fields:
            lines.append(f"- {label} · {md_text(', '.join(fields))}")
    policy = item.gate["policy"]
    lines.extend(
        [
            f"- Candidate gate · {'passed' if item.gate['passed'] else 'failed'} "
            f"with a minimum success rate of {pct(policy['min_success'])}.",
            *[f"- {md_text(text)}" for text in item.gate["failures"] + item.gate["warnings"]],
            "",
            "The success gate covers all candidate trials. Deltas use only identical task definitions, "
            "one vote per task. Missing data stays unavailable. A passing decision does not authorize "
            "execution or spending.",
            "",
        ]
    )
    return "\n".join(lines)
