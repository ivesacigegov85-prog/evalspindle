"""Open trusted complete export directories in a temporary, local-only Studio session."""

from pathlib import Path

from pydantic import TypeAdapter

from ..core.models import Id
from ..core.report import Report
from ..storage.database import Store, cells, runs
from .archive import InconsistentReport, load_archive, verify
from .export import EXTENSIONS


def checked_reports(root: Path) -> list[Report]:
    """Accept one complete set or a folder of sibling sets with their baselines."""
    root = root.resolve(strict=True)
    paths = sorted(root.glob("*/report.json"))
    if (root / "report.json").is_file():
        paths.insert(0, root / "report.json")
    if not paths:
        raise InconsistentReport("No exported reports in this directory")
    sources = {}
    reports = []
    for path in paths:
        if path.parent.is_symlink() or not path.resolve().is_relative_to(root):
            raise InconsistentReport("Report directories must be local children")
        for ext in EXTENSIONS.values():
            file = path.with_suffix("." + ext)
            if file.is_symlink() or not file.is_file() or file.resolve().parent != path.parent:
                raise InconsistentReport("Each export must be a regular file in its own set")
        report = load_archive(path)
        TypeAdapter(Id).validate_python(report.id)
        if report.id in sources:
            raise InconsistentReport("Duplicate run identifier")
        sources[report.id] = path
        reports.append(report)
    for report in reports:
        pinned = report.manifest.get("baseline")
        baseline = sources.get(pinned["id"]) if pinned else None
        verify(sources[report.id].parent, baseline)
        if load_archive(sources[report.id]) != report:
            raise InconsistentReport("Archive changed while loading")
    return reports


class ReviewStore(Store):
    """Temporary SQLite workspace. Keep historical totals separate from live reservations."""

    def __init__(self):
        super().__init__(":memory:")
        self.archived_exposure: dict[str, dict[str, float]] = {}

    def exposure(self, *, run_id=None, cell=None):
        if run_id in self.archived_exposure and cell is None:
            return self.archived_exposure[run_id].copy()
        return super().exposure(run_id=run_id, cell=cell)

    def load(self, root: Path) -> tuple[int, int]:
        if self.recent():
            raise InconsistentReport("Review requires an empty temporary workspace")
        reports = checked_reports(root)
        with self.engine.begin() as conn:
            for report in reports:
                record = report.model_dump(
                    mode="json",
                    exclude={"format_version", "results", "exposure", "comparisons", "gates"},
                )
                # Report.read rebuilds comparisons inside each matrix before applying baselines.
                if report.manifest.get("baseline"):
                    count = len(report.manifest["plan"]["agents"]) - 1
                    record["manifest"]["baseline_comparisons"] = report.comparisons[count:]
                conn.execute(runs.insert(), record)
                conn.execute(
                    cells.insert(),
                    [
                        {
                            "run_id": report.id,
                            "ordinal": i,
                            "cell": f"{row.agent}:{row.task_id}:{row.trial}",
                            "result": row.model_dump(mode="json"),
                        }
                        for i, row in enumerate(report.results)
                    ],
                )
                self.archived_exposure[report.id] = report.exposure.copy()
        for report in reports:
            if Report.read(self, report.id) != report:
                raise InconsistentReport("Workspace differs from the original evidence")
        return len(reports), sum(r.completed for r in reports)
