"""Check six exported files and reconstruct the recorded decisions without running an agent."""

from pathlib import Path

from .. import __version__
from ..core.metrics import summarize
from ..core.models import digest
from ..core.report import Report, compare_reports, summarize_final
from .export import EXTENSIONS, render


class InconsistentReport(ValueError):
    """A diagnostic safe to display without echoing evidence or local file contents."""


def load_archive(path: Path) -> Report:
    """RC1 and RC2 share a format, grading semantics and byte-identical renderers."""
    report = Report.model_validate_json(path.read_bytes())
    try:
        report.require_complete()
    except ValueError as error:
        raise InconsistentReport(
            "Incomplete trial matrix or task fingerprint mismatch. Check for redaction."
        ) from error
    if report.manifest["environment"]["engine"] not in {"1.0.0rc1", __version__}:
        raise InconsistentReport("Use the EvalSpindle version recorded in the archive.")
    return report


def verify(directory: Path, baseline: Path | None = None) -> tuple[int, bool]:
    report = load_archive(directory / "report.json")
    reconstructed = report.model_copy(deep=True)
    summarize_final(reconstructed.results, report.manifest["plan"]["weights"])
    if reconstructed.results != report.results:
        raise InconsistentReport("Repeated outcome agreement or weighted scores differ.")
    reconstructed.summary = summarize(reconstructed.results)
    if reconstructed.summary != report.summary:
        raise InconsistentReport("Summary does not match the recorded trials.")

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
        external = [compare_reports(prior, reconstructed, pairs[name], name) for name in names]
    elif baseline is not None:
        raise InconsistentReport("This report has no external baseline.")

    reconstructed.gates = {}
    reconstructed.assess(external)
    if reconstructed.comparisons != report.comparisons or reconstructed.gates != report.gates:
        raise InconsistentReport("Comparison or quality decision differs from the archive.")
    for fmt, suffix in EXTENSIONS.items():
        name = "report." + suffix
        saved = directory / name
        if not saved.is_file() or saved.read_bytes() != render(report, fmt).encode("utf-8"):
            raise InconsistentReport(f"{name} is missing or does not match the rendered bytes.")
    return report.completed, all(gate["passed"] for gate in report.gates.values())
