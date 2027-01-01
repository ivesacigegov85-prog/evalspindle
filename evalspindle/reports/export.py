"""Deterministic, self-contained evidence exports. Reading a report never runs an agent."""

from __future__ import annotations

import csv
import html
import io
import json
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..core.models import Result, canonical
from ..core.report import Report

EXTENSIONS = {
    "html": "html",
    "markdown": "md",
    "json": "json",
    "csv": "csv",
    "junit": "xml",
    "github": "github.md",
}
MIMES = {
    "html": "text/html",
    "markdown": "text/markdown",
    "github": "text/markdown",
    "json": "application/json",
    "csv": "text/csv",
    "junit": "application/xml",
}


def pct(n: float | None) -> str:
    return "N/A" if n is None else f"{n:.1%}"


def money(n: float | None) -> str:
    if n is None:
        return "N/A"
    return "$" + f"{n:.9f}".rstrip("0").rstrip(".") if n else "$0.00"


def ms(n: float | None) -> str:
    return "N/A" if n is None else f"{n:.2f} ms"


def shown(v: Any) -> str:
    return "N/A" if v is None else str(v)


def agent_rows(r: Report) -> list[list[str]]:
    return [
        [
            name,
            pct(v["success"]),
            f"{v['passed']}/{v['count']}",
            ms(v["mean_ms"]),
            ms(v["p95_ms"]),
            shown(v["input_tokens"]),
            shown(v["output_tokens"]),
            shown(v["cached_tokens"]),
            money(v["cost_usd"]),
            str(v["tool_calls"]),
            str(v["errors"]),
            str(v["retries"]),
            pct(v["stability"]),
        ]
        for name, v in r.summary["agents"].items()
    ]


AGENT_HEADER = [
    "Agent",
    "Pass rate",
    "Passed",
    "Mean",
    "P95",
    "In",
    "Out",
    "Cached",
    "Cost",
    "Tools",
    "Errors",
    "Retries",
    "Stability",
]
GATE_HEADER = ["Agent", "Gate", "Failures", "Warnings"]


def gate_rows(r: Report) -> list[list[str]]:
    return [
        [
            name,
            "Pass" if gate["passed"] else "Fail",
            ", ".join(gate["failures"]) or "—",
            ", ".join(gate["warnings"]) or "—",
        ]
        for name, gate in r.gates.items()
    ]


RESULT_HEADER = ["Task", "Version", "Agent", "Trial", "Status", "Score", "Time", "Cost", "Reason"]
BINS = ["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"]


def result_row(row: Result) -> list[str]:
    return [
        row.task_name,
        row.version,
        row.agent,
        str(row.trial),
        row.status,
        pct(row.score),
        ms(row.elapsed_ms),
        money(row.cost_usd),
        row.reason or "",
    ]


def context(r: Report) -> dict[str, Any]:
    p = r.manifest["plan"]
    return {
        "run_id": r.id,
        "signature": r.signature,
        "started_utc": r.created,
        "finished_utc": r.finished,
        "environment": r.manifest["environment"],
        "agents": p["agents"],
        "judge": p["judge"],
        "prices": r.manifest["pricing"],
        "exposure": r.exposure,
        "gates": r.gates,
        "success": r.summary["success"],
        "cost_usd": r.summary["cost_usd"],
        "duration_ms": r.summary["duration_ms"],
        "distribution": dict(zip(BINS, r.summary["score_bins"], strict=True)),
        "comparisons": [{k: v for k, v in c.items() if k != "tasks"} for c in r.comparisons],
        "limitations": r.manifest["limitations"],
    }


def md_text(value: object) -> str:
    raw = str(value).replace("\r", " ").replace("\n", " ").replace("@", "＠")
    return re.sub(r"([\\|*_\x60~!\[\]#])", r"\\\1", html.escape(raw, quote=False))


def md_table(header: list[str], rows: list[list[str]]) -> str:
    def line(values):
        return "| " + " | ".join(md_text(x) for x in values) + " |"

    return "\n".join([line(header), line(["---"] * len(header)), *(line(row) for row in rows)])


def markdown(r: Report, *, compact: bool = False) -> str:
    s = r.summary
    lines = [
        f"# EvalSpindle · {md_text(r.label)}",
        f"{md_text(r.status)} · {r.completed}/{r.total} trials · **{pct(s['success'])} passed** · "
        f"{money(s['cost_usd'])} estimated · {money(r.exposure['held'])} held · {ms(s['duration_ms'])} summed time",
        "## Agent comparison",
        md_table(AGENT_HEADER, agent_rows(r)),
        "## Quality gates",
        md_table(GATE_HEADER, gate_rows(r)),
        "## Score distribution",
        md_table(BINS, [[str(v) for v in s["score_bins"]]]),
    ]
    for c in r.comparisons:
        lines.append(
            f"**{md_text(c['baseline'])} → {md_text(c['candidate'])}** · {c['matched']} matched · "
            f"{pct(c['success']['before'])} → {pct(c['success']['after'])} · "
            f"{ms(c['time_ms']['before'])} → {ms(c['time_ms']['after'])} · "
            f"{money(c['cost_usd']['before'])} → {money(c['cost_usd']['after'])} per trial · "
            f"Settings changed {md_text(', '.join(x['field'] for x in c.get('configuration', [])) or 'none')} · "
            f"Regressions {md_text(', '.join(c['regressions']) or 'none')} · "
            f"Excluded changes {md_text(', '.join(c['changed']) or 'none')}"
        )
    rows = r.results
    if compact:
        rows = sorted(rows, key=lambda row: row.status == "passed")[:80]
        if len(r.results) > len(rows):
            lines.append(
                f"First {len(rows)} results with failures first. See the report for complete evidence."
            )
    lines.extend(
        ["## Objective results", md_table(RESULT_HEADER, [result_row(row) for row in rows])]
    )
    if any(row.judge for row in rows):
        lines.extend(
            [
                "## Subjective model verdicts (excluded from pass/fail)",
                md_table(
                    ["Task", "Agent", "Trial", "Verdict"],
                    [
                        [row.task_id, row.agent, str(row.trial), canonical(row.judge)]
                        for row in rows
                        if row.judge
                    ],
                ),
            ]
        )
    ctx = context(r)
    lines.append("## Reproduction context")
    for k in (
        "run_id",
        "signature",
        "started_utc",
        "finished_utc",
        "environment",
        "agents",
        "judge",
        "prices",
    ):
        text = canonical(ctx[k])
        if compact and len(text) > 4000:
            text = text[:4000] + "…"
        lines.append(f"- **{md_text(k)}** {md_text(text)}")
    lines.extend(
        ["## Scope and limitations", "\n".join("- " + md_text(item) for item in ctx["limitations"])]
    )
    return "\n\n".join(lines) + "\n"


def html_report(r: Report) -> str:
    def esc(value: object) -> str:
        return html.escape(str(value))

    def table(header: list[str], rows: list[list[str]]) -> str:
        head = "".join(f"<th>{esc(k)}</th>" for k in header)
        body = "".join(
            "<tr>" + "".join(f"<td>{esc(v)}</td>" for v in row) + "</tr>" for row in rows
        )
        return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'

    s = r.summary
    labels = [
        ("Pass rate", pct(s["success"])),
        ("Trials", f"{r.completed} / {r.total}"),
        ("Mean duration", ms(s["mean_ms"])),
        ("Estimated spend", money(s["cost_usd"])),
        ("Held", money(r.exposure["held"])),
    ]
    metrics = "".join(f"<section><small>{k}</small><b>{v}</b></section>" for k, v in labels)
    cards = "".join(
        f'<div>{b}<progress value="{v}" max="{max(1, r.completed)}"></progress> {v}</div>'
        for b, v in zip(BINS, s["score_bins"], strict=True)
    )
    details = []
    for row in r.results:
        details.append(
            f"<details><summary>{esc(row.task_id)} · {esc(row.agent)} #{row.trial} · {esc(row.status)}</summary>"
            + table(
                ["Check", "Required", "Passed", "Evidence"],
                [[c.label, shown(c.required), shown(c.passed), c.detail] for c in row.checks],
            )
            + f"<h3>Visible output</h3><pre>{esc(canonical(row.output))}</pre>"
            + (
                f"<h3>Subjective model verdict · separate from checks</h3><pre>{esc(canonical(row.judge))}</pre>"
                if row.judge
                else ""
            )
            + "<h3>Recorded timeline</h3>"
            + table(
                ["UTC", "ms", "Event", "Data"],
                [[e.at, ms(e.ms), e.kind, canonical(e.data)] for e in row.events],
            )
            + "</details>"
        )
    comp = "".join(
        f"<h3>{esc(c['baseline'])} → {esc(c['candidate'])} · {c['matched']} matched</h3>"
        + table(
            [
                "Task",
                "Before",
                "After",
                "Change",
                "Cost before",
                "Cost after",
                "Time before",
                "Time after",
            ],
            [
                [
                    x["name"],
                    pct(x["before"]),
                    pct(x["after"]),
                    f"{x['delta'] * 100:+.1f} pp",
                    money(x["old_usd"]),
                    money(x["new_usd"]),
                    ms(x["old_ms"]),
                    ms(x["new_ms"]),
                ]
                for x in c["tasks"]
            ],
        )
        for c in r.comparisons
    )
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>{esc(r.label)} · EvalSpindle</title><style>
:root{{font:15px system-ui;color-scheme:light dark;--line:#8884;--ink:#634acb}}body{{max-width:1140px;margin:3em auto;padding:0 4%}}
header{{color:var(--ink);font-weight:750}}h1{{letter-spacing:-.04em;margin:.6em 0 .15em}}h2{{margin:2em 0 .8em;letter-spacing:-.025em;font-size:1.3em}}
.row{{display:flex;flex-wrap:wrap;gap:1em;margin:1.5em 0}}section{{border:1px solid var(--line);padding:18px;border-radius:12px;flex:1;min-width:140px}}
b{{display:block;margin-top:.3em;font-size:1.65em;letter-spacing:-.05em}}small{{opacity:.75}}.scroll{{overflow:auto}}
table{{font-size:.88em;border-spacing:0;width:100%;text-align:left}}th,td{{padding:10px;border-bottom:1px solid var(--line);min-width:4em;max-width:450px;overflow-wrap:anywhere}}
th{{white-space:nowrap;background:#8881}}details{{border-top:1px solid var(--line);padding:1em 0}}summary{{cursor:pointer;font-weight:600}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere;background:#8881;padding:1em;border-radius:10px}}
progress{{display:block;accent-color:var(--ink);width:140px;margin-top:8px}}@media(prefers-color-scheme:dark){{:root{{--ink:#b6a0ff}}}}
</style><header>◆ &nbsp;EvalSpindle &nbsp; / &nbsp; Experiment report</header>
<h1>{esc(r.label)}</h1><small>{esc(r.created)} · {esc(r.status)} · {esc(r.id)}</small>
<div class="row">{metrics}</div><h2>Agent comparison</h2>{table(AGENT_HEADER, agent_rows(r))}{comp}
<h2>Quality gates</h2>{table(GATE_HEADER, gate_rows(r))}
<h2>Score distribution</h2><div class="row">{cards}</div><h2>Objective results</h2>
{table(RESULT_HEADER, [result_row(row) for row in r.results])}
<h2>Checks and recorded events</h2>{"".join(details)}
<h2>Reproduction context and limitations</h2><pre>{esc(json.dumps(context(r), indent=2, ensure_ascii=False))}</pre></html>"""


def spreadsheet_cell(v: Any) -> str:
    text = shown(v)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\r", "\n", "\t")):
        return "'" + text
    return text


def csv_report(r: Report) -> str:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n")
    meta = context(r)
    columns = [
        "task_id",
        "task_name",
        "version",
        "task_hash",
        "agent",
        "trial",
        "status",
        "reason",
        "score",
        "elapsed_ms",
        "cost_usd",
        "held_usd",
        "tool_calls",
        "errors",
        "retries",
    ]
    writer.writerow(
        [
            *columns,
            "input_tokens",
            "output_tokens",
            "cached_tokens",
            "cache_write_tokens",
            "judge",
            *["run_" + k for k in meta],
        ]
    )
    extra = [
        v if isinstance(v, str) else canonical(v) if v is not None else "N/A" for v in meta.values()
    ]
    for row in r.results:
        values = (
            [getattr(row, k) for k in columns]
            + list(row.usage.model_dump().values())
            + [canonical(row.judge), *extra]
        )
        writer.writerow([spreadsheet_cell(val) for val in values])
    return stream.getvalue()


def junit_report(r: Report) -> str:
    n_errors = sum(row.status in {"blocked", "timeout", "error", "cancelled"} for row in r.results)
    suite = ET.Element(
        "testsuite",
        name=r.label,
        tests=str(len(r.results)),
        failures=str(r.summary["failed"] - n_errors),
        errors=str(n_errors),
        time=f"{r.summary['duration_ms'] / 1000:.6f}",
        timestamp=r.created,
    )
    props = ET.SubElement(suite, "properties")
    for k, v in context(r).items():
        ET.SubElement(props, "property", name=k, value=canonical(v))
    for row in r.results:
        case = ET.SubElement(
            suite,
            "testcase",
            classname=f"{row.agent}.{row.category}",
            name=f"{row.task_id}@{row.version}#{row.trial}",
            time=f"{row.elapsed_ms / 1000:.6f}",
        )
        if row.status != "passed":
            problem = ET.SubElement(
                case,
                "failure" if row.status == "failed" else "error",
                type=row.status,
                message=row.reason or row.status,
            )
            problem.text = "\n".join(c.detail for c in row.checks if not c.passed)
        ET.SubElement(case, "system-out").text = canonical(row.model_dump(exclude={"events"}))
    return re.sub(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]",
        "",
        ET.tostring(suite, encoding="unicode", xml_declaration=True),
    )


RENDERERS: dict[str, Callable[[Report], str]] = {
    "html": html_report,
    "json": lambda r: r.model_dump_json(indent=2) + "\n",
    "csv": csv_report,
    "markdown": markdown,
    "junit": junit_report,
    "github": lambda r: markdown(r, compact=True),
}


def render(report: Report, fmt: str) -> str:
    if fmt not in RENDERERS:
        raise ValueError(f"Unknown format: {fmt}")
    return RENDERERS[fmt](report)


def write_reports(
    report: Report, directory: Path | str, formats: list[str] | None = None
) -> list[Path]:
    base = Path(directory)
    base.mkdir(parents=True, exist_ok=True)
    outputs = []
    for fmt in formats or list(RENDERERS):
        data = render(report, fmt)
        dest = base / ("report." + EXTENSIONS[fmt])
        with tempfile.NamedTemporaryFile(dir=base, delete=False) as fh:
            fh.write(data.encode())
        try:
            os.replace(fh.name, dest)
        finally:
            Path(fh.name).unlink(missing_ok=True)
        outputs.append(dest)
    return outputs
