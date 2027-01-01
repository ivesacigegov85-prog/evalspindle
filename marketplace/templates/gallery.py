"""Build an offline bilingual index for one or more trusted, complete report directories."""

import argparse
from base64 import b64encode
from html import escape
from pathlib import Path
from urllib.parse import quote

from evalspindle import Report
from evalspindle.reports.export import EXTENSIONS, money, ms, pct, render

HERE = Path(__file__).resolve().parent
FORMATS = {
    "markdown": "Markdown",
    "json": "JSON",
    "csv": "CSV",
    "junit": "JUnit",
    "github": "GitHub",
}


def label(en: str, zh: str) -> str:
    return f'<span lang="en">{escape(en)}</span><span lang="zh-CN">{escape(zh)}</span>'


def read_set(root: Path, directory: Path) -> tuple[Report, str]:
    source = directory.resolve(strict=True)
    if not source.is_relative_to(root) or source == root:
        raise ValueError("Each report directory must be below the output folder")
    files = {fmt: source / ("report." + suffix) for fmt, suffix in EXTENSIONS.items()}
    if not all(
        p.is_file() and p.resolve().parent == source and not p.is_symlink() for p in files.values()
    ):
        raise ValueError("Expected six regular report files in each directory")
    report = Report.model_validate_json(files["json"].read_bytes())
    report.require_complete()
    if not report.gates or set(report.gates) != set(report.summary["agents"]):
        raise ValueError("Missing per-agent gates")
    for fmt, file in files.items():
        if file.read_bytes() != render(report, fmt).encode("utf-8"):
            raise ValueError("Run the report checker before indexing changed exports")
    return report, "./" + quote(source.relative_to(root).as_posix()) + "/report."


def passed(report: Report) -> bool:
    return all(item["passed"] is True for item in report.gates.values())


def card(report: Report, base: str, name: str) -> str:
    success = passed(report)
    state = label("Gate passed", "门禁通过") if success else label("Gate failed", "门禁未通过")
    s = report.summary
    agents = "".join(
        f"<li><code>{escape(agent)}</code><span>{int(stats['passed'])} / {int(stats['count'])}</span></li>"
        for agent, stats in s["agents"].items()
    )
    # A task may regress against several agents. Name it once in the directory.
    changes = sorted({item for diff in report.comparisons for item in diff["regressions"]})
    note = ""
    if changes:
        note = f'<p class="diff">{label("Regressed tasks", "退化任务")} · {escape(", ".join(changes))}</p>'
    links = "".join(
        f'<a href="{base}{EXTENSIONS[fmt]}" download>{text}</a>' for fmt, text in FORMATS.items()
    )
    return f"""<article class="{"ok" if success else "fail"}">
<div class="top"><div class="path">{escape(name)}</div><strong>{state}</strong></div>
<h2>{escape(report.label)}</h2>
<div class="sub"><code>{escape(report.id[:8])}</code> · {escape(report.created[:19].replace("T", " "))} UTC</div>
<dl>
<div><dt>{label("Pass rate", "通过率")}</dt><dd>{pct(s["success"])}</dd></div>
<div><dt>{label("Mean time", "平均耗时")}</dt><dd>{ms(s["mean_ms"])}</dd></div>
<div><dt>{label("API estimate", "API 预估费用")}</dt><dd>{money(s["cost_usd"])}</dd></div>
</dl>
<ul>{agents}</ul>{note}
<div class="links"><a class="open" href="{base}html">{label("Open report", "查看报告")} <span aria-hidden="true">→</span></a>{links}</div>
</article>"""


def gallery(output: Path, directories: list[Path], lang: str = "en") -> str:
    """Return a standalone HTML document with links relative to output."""
    if output.suffix.lower() != ".html" or not directories or lang not in ("en", "zh"):
        raise ValueError("Choose an HTML destination, input reports and a supported language")
    root = output.parent.resolve(strict=True)
    sources = [read_set(root, path) for path in directories]
    count = len(sources)
    if len({report.id for report, _ in sources}) != count:
        raise ValueError("Duplicate run ID")
    gates = sum(passed(r) for r, _ in sources)
    trials = sum(r.completed for r, _ in sources)
    cards = "".join(
        card(report, base, path.resolve().name)
        for (report, base), path in zip(sources, directories, strict=True)
    )
    css = (HERE / "gallery.css").read_text(encoding="utf-8")
    mark = b64encode((HERE.parents[1] / "web/public/mark.svg").read_bytes()).decode("ascii")
    return f"""<!doctype html>
<html lang="{"zh-CN" if lang == "zh" else "en"}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'">
<title>EvalSpindle · Report library · 报告目录</title>
<style>{css}</style></head>
<body><header><div class="wrap bar"><b><img width="30" height="30" src="data:image/svg+xml;base64,{mark}" alt="">EvalSpindle</b>
<fieldset><legend>Language / 语言</legend>
<input type="radio" name="lang" id="english" {"checked" if lang == "en" else ""}><label for="english">English</label>
<input type="radio" name="lang" id="chinese" {"checked" if lang == "zh" else ""}><label for="chinese">中文</label>
</fieldset></div></header>
<main class="wrap">
<h1>{label("Report library", "报告目录")}</h1>
<p>{label("Open an experiment to inspect its checks, costs and recorded events. No model calls are made.", "打开报告可查看客观断言、费用和已记录事件。离线浏览不会调用模型。")}</p>
<div class="totals">
<b>{count} {label("reports", "份报告")}</b>
<b>{trials:,} {label("trials", "个试次")}</b>
<b>{gates} / {count} {label("passed all gates", "通过全部门禁")}</b>
</div>
<div class="grid">{cards}</div>
<footer>{label("Each report uses its own tasks and thresholds. N/A means unavailable. API estimates exclude infrastructure costs.", "每份报告使用各自的任务和门槛。N/A 表示数据不可用。API 预估费用不含基础设施成本。")}</footer>
</main></body></html>
"""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directories", nargs="+", type=Path)
    parser.add_argument("-o", "--output", required=True, type=Path)
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    args = parser.parse_args(argv)
    try:
        data = gallery(args.output, args.directories, args.lang)
        with args.output.open("x", encoding="utf-8", newline="\n") as dest:
            dest.write(data)
    except FileExistsError:
        parser.exit(1, "Destination already exists. Choose a new output file.\n")
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        ArithmeticError,
        RecursionError,
    ):
        parser.exit(1, "Check the output directory and the six files of each complete report.\n")


if __name__ == "__main__":
    main()
