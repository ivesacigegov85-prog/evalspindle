"""Check six exported files and reconstruct the recorded decisions without running an agent."""

from itertools import pairwise
from pathlib import Path

from pydantic import TypeAdapter

from .. import __version__
from ..core.metrics import aggregate_usage, decimal_total, summarize
from ..core.models import Id, Result, Task, Usage, canonical, digest
from ..core.report import LEGACY_COMPARISONS, Report, _compare_recorded, summarize_final
from ..evaluators.checks import accepted, dimensions
from .export import EXTENSIONS, render

_STRUCTURE_ERRORS = (
    ValueError,
    LookupError,
    TypeError,
    ArithmeticError,
    AttributeError,
    RecursionError,
)


class InconsistentReport(ValueError):
    """A diagnostic safe to display without echoing evidence or local file contents."""


def load_archive(path: Path) -> Report:
    """Parse supported exports without exposing validation inputs in diagnostics."""
    try:
        report = Report.model_validate_json(path.read_bytes())
    except _STRUCTURE_ERRORS:
        raise InconsistentReport("Invalid report JSON or unsupported structure.") from None
    check_trials(report)
    return report


def _check_events(row: Result, task: Task) -> None:
    events = row.events
    verdicts = [e.data for e in events if e.kind == "judge"]
    terminal = events[-1].data if events else None
    # An adapter may raise AgentError() without a public message. The event keeps
    # the empty string and the result stores the absent reason as null.
    if isinstance(terminal, dict) and terminal.get("reason") == "" and row.reason is None:
        terminal = {**terminal, "reason": None}
    errors = sum(e.kind in {"error", "timeout", "blocked"} for e in events)
    if row.judge is not None and "error" in row.judge:
        errors += 1
    if (
        not events
        or events[0].kind != "init"
        or events[-1].kind != "finish"
        or terminal != {"status": row.status, "reason": row.reason}
        or events[-1].attempt != row.retries + 1
        or events[-1].ms < row.elapsed_ms
        or any(e.seq != i or e.ms < 0 for i, e in enumerate(events, start=1))
        or any(a.ms > b.ms for a, b in pairwise(events))
        or sum(e.kind == "request" for e in events) != row.calls
        or sum(e.kind == "retry" for e in events) != row.retries
        or errors != row.errors
        or verdicts != ([row.judge] if row.judge is not None else [])
    ):
        raise InconsistentReport("Trial timeline or terminal outcome differs from the record.")
    # A blocked attempt over the tool limit is visible but never dispatched.
    attempts = sum(e.kind == "tool_call" for e in events)
    if min(attempts, task.limits.max_tools) != row.tool_calls:
        raise InconsistentReport("Trial tool count differs from the recorded calls.")
    usage = []
    fees: list[float] = []
    for event in events:
        if event.kind != "usage":
            continue
        data = event.data
        if not isinstance(data, dict):
            raise InconsistentReport("Invalid usage event.")
        usage.append(Usage.model_validate({k: data[k] for k in Usage.model_fields}))
        fee = data["cost_usd"]
        if fee is not None:
            if isinstance(fee, bool) or not isinstance(fee, int | float) or fee < 0:
                raise InconsistentReport("Invalid usage amount.")
            fees.append(fee)
    # A request that failed before returning usage contributes unknown counts.
    unpriced = len(fees) < len(usage)
    if len(usage) < row.calls:
        usage.append(Usage())
    if len(usage) > row.calls or aggregate_usage(usage) != row.usage:
        raise InconsistentReport("Trial token totals differ from the usage events.")
    complete = len(fees) == row.calls and row.calls > 0 and not row.held_usd
    if (complete and row.cost_usd is None) or (
        row.cost_usd is not None
        and (row.held_usd or unpriced or float(decimal_total(fees)) != row.cost_usd)
    ):
        raise InconsistentReport("Trial cost differs from the usage events.")


def _check_grades(row: Result, task: Task, initial_state: str) -> None:
    """Check recorded verdicts and weights. Never execute a rule, plugin or judge."""
    if row.task_name != task.name or row.category != task.category:
        raise InconsistentReport("Trial name or category differs from the task definition.")
    passed = row.status == "passed"
    if row.checks or row.status in {"passed", "failed"}:
        events = [e for e in row.events if e.attempt == row.retries + 1]
        checks = [e for e in events if e.kind == "checks"]
        outputs = [e for e in events if e.kind == "output" and checks and e.seq < checks[0].seq]
        if (
            len(checks) != 1
            or checks[0].data != [c.model_dump(mode="json") for c in row.checks]
            or not outputs
            or canonical(outputs[-1].data) != canonical(row.output)
            or len(row.checks) != len(task.rules)
            or any(
                (c.kind, c.required, c.weight, c.dimension)
                != (r.kind, r.required, r.weight, r.dimension)
                for c, r in zip(row.checks, task.rules, strict=True)
            )
        ):
            raise InconsistentReport("Recorded output or checks differ from the task and timeline.")
        if row.status in {"passed", "failed"} and accepted(row.checks, task) != passed:
            raise InconsistentReport("Trial status contradicts the objective checks.")
        # A workspace without mutations has a known final state. Modified workspaces
        # may contain redacted values, so their private state cannot be reconstructed.
        if not any(e.kind in {"file_change", "state_change"} for e in events) and (
            digest([row.status, row.output, initial_state]) != row.outcome_hash
        ):
            raise InconsistentReport("Observable outcome differs from its recorded fingerprint.")
    expected = dimensions(
        task,
        row.checks,
        passed,
        row.status == "blocked",
        row.elapsed_ms,
        row.cost_usd,
        row.tool_calls,
    )
    # Agreement is reconstructed separately over all repeats.
    if expected != {**row.dimensions, "stability": None}:
        raise InconsistentReport("Trial dimensions differ from the recorded measurements.")


def check_trials(report: Report) -> None:
    """Reconcile one report's trial evidence without files, an external baseline or execution.

    Cross-report decisions and the six rendered files are checked separately by verify().
    Consistency alone cannot prove where an archive came from.
    """
    try:
        report.require_complete()
        if report.manifest["environment"]["engine"] not in (*LEGACY_COMPARISONS, __version__):
            raise InconsistentReport("Use the EvalSpindle version recorded in the archive.")
        pinned = report.manifest.get("baseline")
        if pinned is not None:
            TypeAdapter(dict[Id, Id]).validate_python(pinned["pairs"])
            if not isinstance(pinned["id"], str) or not isinstance(pinned["report_hash"], str):
                raise ValueError
        _check_results(report)
    except InconsistentReport:
        raise
    except _STRUCTURE_ERRORS:
        raise InconsistentReport(
            "Invalid report structure, incomplete trial matrix or task fingerprint mismatch. "
            "Check for redaction."
        ) from None


def _check_results(report: Report) -> None:
    tasks = {t["id"]: Task.model_validate(t) for t in report.manifest["plan"]["suite"]["tasks"]}
    initial = {k: digest(task.environment) for k, task in tasks.items()}
    reconstructed = []
    for row in report.results:
        task = tasks[row.task_id]
        _check_events(row, task)
        _check_grades(row, task, initial[row.task_id])
        # Only dimensions and score change during repeat aggregation. Leave potentially
        # large traces shared and read-only, and never modify the caller's report.
        reconstructed.append(row.model_copy(update={"dimensions": row.dimensions.copy()}))
    summarize_final(reconstructed, report.manifest["plan"]["weights"])
    if reconstructed != report.results:
        raise InconsistentReport("Repeated outcome agreement or weighted scores differ.")
    if canonical(summarize(reconstructed)) != canonical(report.summary):
        raise InconsistentReport("Summary does not match the recorded trials.")


def verify(directory: Path, baseline: Path | None = None) -> tuple[int, bool]:
    try:
        return _verify(directory, baseline)
    except InconsistentReport:
        raise
    except _STRUCTURE_ERRORS:
        raise InconsistentReport("Invalid archive structure or inconsistent trial data.") from None


def _verify(directory: Path, baseline: Path | None) -> tuple[int, bool]:
    report = load_archive(directory / "report.json")
    reconstructed = report.model_copy(update={"gates": {}, "comparisons": []})
    pinned = report.manifest.get("baseline")
    external = []
    if pinned is not None:
        if baseline is None:
            raise InconsistentReport("Supply the original baseline JSON with --baseline.")
        prior = load_archive(baseline)
        if prior.id != pinned["id"] or digest(prior) != pinned["report_hash"]:
            raise InconsistentReport("The supplied baseline differs from the recorded one.")
        pairs = pinned["pairs"]
        names = [item["name"] for item in report.manifest["plan"]["agents"]]
        if set(pairs) != set(names):
            raise InconsistentReport("Baseline selections do not cover all agents.")
        external = [_compare_recorded(prior, reconstructed, pairs[name], name) for name in names]
    elif baseline is not None:
        raise InconsistentReport("This report has no external baseline.")

    reconstructed.assess(external)
    if canonical(reconstructed.comparisons) != canonical(report.comparisons) or canonical(
        reconstructed.gates
    ) != canonical(report.gates):
        raise InconsistentReport("Comparison or quality decision differs from the archive.")
    for fmt, suffix in EXTENSIONS.items():
        name = "report." + suffix
        saved = directory / name
        if not saved.is_file() or saved.read_bytes() != render(report, fmt).encode("utf-8"):
            raise InconsistentReport(f"{name} is missing or does not match the rendered bytes.")
    return report.completed, all(gate["passed"] for gate in report.gates.values())
