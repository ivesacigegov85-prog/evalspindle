"""Render a short, read-only triage note from an exported JSON report."""

import sys
from pathlib import Path

from evalspindle import Report


def render(report: Report) -> str:
    lines = [f"Experiment {report.id}", f"Passed {report.summary['passed']} / {report.total}"]
    for row in report.results:
        if row.status != "passed":
            lines.append(f"{row.agent}/{row.task_id} #{row.trial}  {row.status}  {row.reason}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(render(Report.model_validate_json(Path(sys.argv[1]).read_bytes())))
