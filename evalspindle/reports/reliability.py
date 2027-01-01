"""Compact repeatability notes suitable for a pull request."""

from ..core.reliability import StabilityReport
from .export import pct


def stability_markdown(result: StabilityReport) -> str:
    rule = result.policy
    lines = [
        f"# Repeatability · {result.decision.upper()}",
        "",
        f"Run `{result.run_id}` · {len(result.groups)} agent/task pairs · "
        f"{result.repeats} repeats per pair",
        "",
        f"Mixed verdicts **{result.flaky}** · Never passed **{result.never_passed}** · "
        f"Always passed **{result.always_passed}** · Single observations **{result.insufficient}**",
        "",
        f"Require at least {rule.min_repeats} repeats, at most {rule.max_flaky} mixed pairs "
        f"and at least {pct(rule.min_agreement)} agreement "
        f"({result.below_agreement} below threshold).",
        "",
        "| Agent | Task | Passed | Verdict | Agreement | First pass | First non-pass "
        "| First change vs #1 |",
        "|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for g in result.groups:
        verdict = g.verdict.replace("_", " ")
        lines.append(
            f"| `{g.agent}` | `{g.task_id}` | {g.passed}/{g.trials} | {verdict} | "
            f"{pct(g.agreement)} | {g.first_pass or '—'} | {g.first_non_pass or '—'} | "
            f"{g.first_different or '—'} |"
        )
    lines.extend(
        [
            "",
            "Agreement is the share of the most frequent outcome (status, visible output and "
            "final state). A repeatable error can reach 100%. Check task success separately.",
            "",
            "The last three columns are trial numbers. Inspect those trials in Studio or "
            "use `evalspindle replay` against the original database.",
        ]
    )
    return "\n".join(lines) + "\n"
