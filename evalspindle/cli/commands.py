"""Terminal interface. Exit 1 means gate failure. Exit 2 means invalid run or configuration."""

from __future__ import annotations

import functools
import json
import os
from pathlib import Path
from typing import Annotated, Literal

import typer
from sqlalchemy.exc import SQLAlchemyError

from .. import __version__
from ..adapters.registry import Registry
from ..benchmarks.catalog import catalog
from ..core.analysis import Scenario, analyze
from ..core.definitions import dump_suite
from ..core.metrics import check_gate, stats
from ..core.models import Gate
from ..core.reliability import RepeatPolicy, diagnose_stability
from ..core.report import Report, compare_reports
from ..core.safety import PolicyViolation, Redactor
from ..reports.archive import InconsistentReport, load_archive
from ..reports.archive import verify as verify_archive
from ..reports.decision import decision_markdown
from ..reports.export import money, ms, pct, render, write_reports
from ..reports.reliability import stability_markdown
from ..reports.review import ReviewStore
from ..runners.engine import Engine, Progress
from ..runners.schedule import scheduled
from ..storage.database import Store
from .config import read_report, resolve_plan, resolve_suite
from .getting_started import diagnostics, initialize

app = typer.Typer(
    name="evalspindle",
    help="Test your agents like software.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    rich_markup_mode=None,
)


def guarded(fn):
    @functools.wraps(fn)
    def safe(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except SQLAlchemyError:
            # A driver exception can carry a DSN, bound parameters or prompt content.
            typer.echo(
                "Error: Database operation failed. Check the workspace and access.", err=True
            )
            raise typer.Exit(2) from None
        except (ValueError, KeyError, OSError, PolicyViolation, ImportError) as error:
            typer.echo("Error: " + Redactor().text(str(error)), err=True)
            raise typer.Exit(2) from None

    return safe


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    db: Annotated[
        str | None, typer.Option(help="SQLite path or PostgreSQL URL", envvar="EVALSPINDLE_DB")
    ] = None,
    version: bool = False,
):
    ctx.obj = db
    if version:
        typer.echo(__version__)
        raise typer.Exit()


@app.command("benchmarks")
def benchmarks():
    """List local benchmark packs."""
    for item in catalog():
        typer.echo(f"{item['id']:<18} {item['count']:>3}  {item['name']}")


@app.command("init")
@guarded
def create_project(
    directory: Annotated[Path, typer.Argument(help="New project folder")] = Path("agent-check"),
):
    """Create an editable local Python agent and three tests, including one intended failure."""
    initialize(directory)
    typer.echo(f"Created {directory} · open README.md in that folder.")
    typer.echo("From the new folder, run: evalspindle run -c plan.yaml -o artifacts/before")
    typer.echo("Expected first run: 2/3 passed. Fix the boundary case in alert_agent.py.")


@app.command()
@guarded
def doctor(
    studio: Annotated[bool, typer.Option(help="Require web packages and a built Studio")] = False,
    as_json: Annotated[bool, typer.Option("--json", help="Print a machine-readable check")] = False,
):
    """Check local capabilities without opening a workspace, loading plugins or making requests."""
    info = diagnostics(studio)
    if as_json:
        typer.echo(json.dumps(info, indent=2))
    else:
        typer.echo(f"EvalSpindle {info['version']} · Python {info['python']} · offline diagnostics")
        typer.echo(f"Starter · {info['starter_tasks']}/10 tasks")
        for key, label in (
            ("sqlite", "SQLite read/write"),
            ("web_packages", "Studio server packages"),
            ("studio_assets", "Studio browser assets"),
            ("postgres_driver", "PostgreSQL driver"),
            ("agents_sdk", "OpenAI Agents SDK"),
        ):
            typer.echo(f"{label} · {'available' if info[key] else 'missing'}")
        if not info["web_packages"] or not info["studio_assets"]:
            typer.echo(
                "Studio is optional. Install the [web] extra and build the UI from source or use a bundled wheel."
            )
        typer.echo("Ready" if info["ok"] else "Required checks failed")
    if not info["ok"]:
        raise typer.Exit(1)


ARCHIVE_ERRORS = (
    OSError,
    ValueError,
    LookupError,
    TypeError,
    ArithmeticError,
    AttributeError,
    RecursionError,
)


@app.command()
def verify(
    directory: Path,
    baseline: Annotated[
        Path | None, typer.Option(help="Original external baseline report.json")
    ] = None,
):
    """Check six rendered files, task fingerprints, metrics and recorded gate decisions."""
    try:
        count, passed = verify_archive(directory, baseline)
    except InconsistentReport as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from None
    except ARCHIVE_ERRORS:
        typer.echo(
            "Could not verify the archive. Check file access, version and structure.", err=True
        )
        raise typer.Exit(1) from None
    unit = "trial" if count == 1 else "trials"
    typer.echo(
        f"Verified {count} {unit} and six files. Recorded quality gate {'passed' if passed else 'failed'}."
    )


@app.command()
@guarded
def review(
    folder: Path,
    check: Annotated[bool, typer.Option(help="Only check the temporary archive workspace")] = False,
    port: Annotated[int, typer.Option(min=1, max=65535)] = 8765,
):
    """Verify one or more trusted export sets and inspect them in a temporary local Studio."""
    with ReviewStore() as store:
        try:
            count, total = store.load(folder)
        except ARCHIVE_ERRORS:
            raise ValueError(
                "Cannot verify this set. Check each export and its original baseline."
            ) from None
        typer.echo(f"Verified in memory · reports {count} · trials {total}")
        if check:
            return
        try:
            import uvicorn

            from ..api.app import create_app
        except ImportError:
            raise ValueError(
                "Install the [web] extra and build or install the bundled Studio"
            ) from None
        typer.echo("Local review only. Model dispatch is disabled. Session data is temporary.")
        uvicorn.run(
            create_app(store=store, allow_models=False),
            host="127.0.0.1",
            port=port,
            access_log=False,
            proxy_headers=False,
        )


@app.command()
@guarded
def validate(suite: str, output: Annotated[Path | None, typer.Option("--output", "-o")] = None):
    """Validate YAML, JSON, or a built-in name. Optionally materialize a versionable file."""
    parsed = resolve_suite(suite)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(
            dump_suite(parsed, "json" if output.suffix == ".json" else "yaml"), encoding="utf-8"
        )
    typer.echo(f"Valid · {parsed.name} · {len(parsed.tasks)} tasks")
    for task in parsed.tasks:
        typer.echo(f"{task.id:<24} {task.version:<8} {task.fingerprint[:12]}")


def progress(tick: Progress) -> None:
    r = tick.result
    typer.echo(
        f"[{tick.completed}/{tick.total}] {tick.run_id} {r.agent} · {r.task_id} #{r.trial} "
        f"{r.status.upper()} {ms(r.elapsed_ms)}",
        err=True,
    )


def show_summary(report) -> None:
    typer.echo(f"{report.id} · {report.status} · {report.completed}/{report.total} trials")
    for agent, item in report.summary["agents"].items():
        typer.echo(
            f"{agent}  {pct(item['success'])} passed  {ms(item['mean_ms'])} mean  "
            f"{money(item['cost_usd'])} estimated  {pct(item['stability'])} agreement"
        )


def show_gate(gate: dict) -> None:
    for warning in gate["warnings"]:
        typer.echo(f"Warning: {warning}", err=True)
    for failure in gate["failures"]:
        typer.echo(f"Gate failed: {failure}", err=True)


@app.command()
@guarded
def run(
    ctx: typer.Context,
    suite: Annotated[
        str | None, typer.Argument(help="Path, pack or task ID. Default: starter")
    ] = None,
    config: Annotated[
        Path | None, typer.Option("--config", "-c", help="Trusted full Plan YAML or JSON")
    ] = None,
    agent: Annotated[
        list[str] | None,
        typer.Option(
            "--agent", "-a", help="Repeat to compare. E.g. reference, quick or openai:MODEL"
        ),
    ] = None,
    task: Annotated[list[str] | None, typer.Option(help="Only these task IDs")] = None,
    plugin: Annotated[
        list[str] | None, typer.Option(help="Explicitly activate a trusted installed plugin")
    ] = None,
    repeats: int | None = None,
    concurrency: int | None = None,
    retries: int | None = None,
    label: str | None = None,
    timeout: float | None = None,
    max_calls: int | None = None,
    max_tools: int | None = None,
    max_tokens: int | None = None,
    task_budget: float | None = None,
    run_budget: float | None = None,
    daily_budget: float | None = None,
    quote: Annotated[
        bool, typer.Option(help="Only show the price preview and plan fingerprint")
    ] = False,
    approve: Annotated[
        str | None, typer.Option(help="Approve exactly the reviewed network quote")
    ] = None,
    resume: str | None = None,
    baseline: str | None = None,
    baseline_agent: str | None = None,
    min_success: float | None = None,
    max_cost_growth: float | None = None,
    max_time_growth: float | None = None,
    max_drop: float | None = None,
    fail_on_warning: bool | None = None,
    require_cost: bool | None = None,
    output: Annotated[
        Path | None, typer.Option("--output", "-o", help="Write all six report formats")
    ] = None,
    github_summary: bool = False,
    quiet: bool = False,
):
    """Run a suite, check every agent and persist trial checkpoints."""
    plan = resolve_plan(
        suite,
        config,
        agent,
        task,
        dict(
            repeats=repeats,
            concurrency=concurrency,
            retries=retries,
            run_usd=run_budget,
            daily_usd=daily_budget,
            label=label,
        ),
        dict(
            timeout_s=timeout,
            max_calls=max_calls,
            max_tools=max_tools,
            max_tokens=max_tokens,
            max_usd=task_budget,
        ),
        dict(
            min_success=min_success,
            max_cost_growth=max_cost_growth,
            max_time_growth=max_time_growth,
            max_drop=max_drop,
            fail_on_warning=fail_on_warning,
            require_cost=require_cost,
        ),
    )
    registry = Registry()
    for extension in plugin or []:
        registry.load(extension)
    with Store(ctx.obj) as store:
        engine = Engine(store, registry)
        preview = engine.quote(plan)
        if quote or preview["requires_approval"]:
            typer.echo(json.dumps(preview, ensure_ascii=False, indent=2))
        if quote:
            return
        old = read_report(store, baseline) if baseline else None
        if github_summary and not os.getenv("GITHUB_STEP_SUMMARY"):
            raise ValueError("GITHUB_STEP_SUMMARY is not set")
        report = engine.run(
            plan,
            approval=approve,
            resume=resume,
            progress=None if quiet else progress,
            baseline=old,
            baseline_agent=baseline_agent,
        )
        show_summary(report)
        if output:
            write_reports(report, output)
        if github_summary:
            with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as stream:
                stream.write(render(report, "github"))
        success = report.status == "completed"
        for diff in report.comparisons:
            typer.echo(
                f"{diff['baseline']} → {diff['candidate']} · {diff['matched']} paired · {len(diff['regressions'])} regressions"
            )
        for gate in report.gates.values():
            show_gate(gate)
            success = success and gate["passed"]
        if not success:
            raise typer.Exit(1)


@app.command()
@guarded
def history(ctx: typer.Context, limit: int = 20):
    """List recorded run IDs and outcomes."""
    with Store(ctx.obj) as store:
        for r in store.recent(limit):
            typer.echo(
                f"{r['id']}  {r['created']}  {r['status']}  {pct((r['summary'] or {}).get('success'))}  {r['label']}"
            )


@app.command()
@guarded
def replay(ctx: typer.Context, run_id: str, task: str, agent: str = "reference", trial: int = 1):
    """Print recorded observations without dispatching an adapter or tool."""
    with Store(ctx.obj) as store:
        result = Engine(store).replay(run_id, agent, task, trial)
        typer.echo("Recorded events only · no execution")
        for event in result.events:
            typer.echo(
                f"{event.seq:03} {event.at} {event.kind:<14} {json.dumps(event.data, ensure_ascii=False)}"
            )


@app.command()
@guarded
def export(
    ctx: typer.Context,
    run_id: str,
    output: Annotated[Path, typer.Option("--output", "-o")] = Path("artifacts"),
    fmt: Annotated[list[str] | None, typer.Option("--format", "-f")] = None,
):
    """Regenerate reports from a run ID or a report.json archive."""
    with Store(ctx.obj) as store:
        for path in write_reports(read_report(store, run_id), output, fmt):
            typer.echo(str(path))


@app.command("compare")
@guarded
def compare_runs(
    ctx: typer.Context,
    before: str,
    after: str,
    base: str | None = None,
    candidate: str | None = None,
    min_success: float = 0.9,
    max_cost_growth: float = 0.30,
    max_time_growth: float | None = None,
    max_drop: float | None = None,
    fail_on_warning: bool = False,
    require_cost: bool = False,
):
    """Compare two run IDs or JSON reports. Select the agents when comparing a matrix."""
    with Store(ctx.obj) as store:
        a, b = read_report(store, before), read_report(store, after)
        a.require_complete()
        b.require_complete()
        diff = compare_reports(a, b, base, candidate)
        summary = stats([r for r in b.results if r.agent == diff["candidate"]])
        policy = Gate(
            min_success=min_success,
            max_cost_growth=max_cost_growth,
            max_time_growth=max_time_growth,
            max_drop=max_drop,
            fail_on_warning=fail_on_warning,
            require_cost=require_cost,
        )
        gate = check_gate(summary, policy, diff)
        typer.echo(json.dumps({**diff, "gate": gate}, ensure_ascii=False, indent=2))
        show_gate(gate)
        if not gate["passed"]:
            raise typer.Exit(1)


@app.command("analyze")
@guarded
def decision(
    ctx: typer.Context,
    before: str,
    after: str,
    base: str | None = None,
    candidate: str | None = None,
    monthly_trials: int | None = None,
    monthly_cap_usd: float | None = None,
    require_continuity: bool = True,
    min_success: float = 0.9,
    max_cost_growth: float = 0.30,
    max_time_growth: float | None = None,
    max_drop: float | None = None,
    fail_on_warning: bool = False,
    require_cost: bool = False,
    enforce: Annotated[bool, typer.Option(help="Exit 1 on block or review")] = False,
    fmt: Annotated[Literal["markdown", "json"], typer.Option("--format", "-f")] = "markdown",
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Create a new file")] = None,
):
    """Produce a paired, trace-free decision brief from completed runs or report.json files."""
    policy = Gate(
        min_success=min_success,
        max_cost_growth=max_cost_growth,
        max_time_growth=max_time_growth,
        max_drop=max_drop,
        fail_on_warning=fail_on_warning,
        require_cost=require_cost,
    )
    scenario = Scenario(
        monthly_trials=monthly_trials,
        monthly_cap_usd=monthly_cap_usd,
        require_continuity=require_continuity,
    )
    database = ":memory:" if before.endswith(".json") and after.endswith(".json") else ctx.obj
    with Store(database) as store:
        a = read_report(store, before)
        b = a if before == after else read_report(store, after)
        result = analyze(a, b, base, candidate, gate=policy, scenario=scenario)
    body = result.model_dump_json(indent=2) + "\n" if fmt == "json" else decision_markdown(result)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(body)
        typer.echo(f"{result.decision.upper()} · {output}")
    else:
        typer.echo(body, nl=False)
    if enforce and result.decision != "pass":
        raise typer.Exit(1)


@app.command("stability")
@guarded
def repeatability(
    ctx: typer.Context,
    source: str,
    agent: Annotated[str | None, typer.Option(help="Only check this agent")] = None,
    min_repeats: Annotated[int, typer.Option(min=2, max=1000)] = 2,
    max_flaky: Annotated[
        int, typer.Option(min=0, max=50000, help="Allowed mixed pass/fail pairs")
    ] = 0,
    min_agreement: Annotated[
        float, typer.Option(min=0, max=1, help="Minimum most-common outcome share")
    ] = 0,
    enforce: Annotated[bool, typer.Option(help="Exit 1 on block or review")] = False,
    fmt: Annotated[Literal["markdown", "json"], typer.Option("--format", "-f")] = "markdown",
    output: Annotated[Path | None, typer.Option("--output", "-o", help="Create a new file")] = None,
):
    """Find intermittent failures in a run ID or report.json. Check correctness separately."""
    policy = RepeatPolicy(min_repeats=min_repeats, max_flaky=max_flaky, min_agreement=min_agreement)
    if source.endswith(".json"):
        report = load_archive(Path(source))
    else:
        with Store(ctx.obj) as store:
            report = Report.read(store, source)
    result = diagnose_stability(report, agent, policy=policy)
    body = result.model_dump_json(indent=2) + "\n" if fmt == "json" else stability_markdown(result)
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(body)
        typer.echo(f"{result.decision.upper()} · {output}")
    else:
        typer.echo(body, nl=False)
    if enforce and result.decision != "pass":
        raise typer.Exit(1)


@app.command()
@guarded
def schedule(
    ctx: typer.Context,
    suite: str = "starter",
    every: float = 60,
    count: int = 2,
    agent: str = "reference",
):
    """Run a bounded number of local tests in the foreground. Interval is in seconds."""
    plan = resolve_plan(suite, None, [agent], None, {}, {}, {})
    with Store(ctx.obj) as store:
        ok = True
        for report in scheduled(Engine(store), plan, count, every):
            show_summary(report)
            ok = ok and check_gate(report.summary, plan.gate)["passed"]
        if not ok:
            raise typer.Exit(1)


@app.command()
@guarded
def studio(
    ctx: typer.Context,
    port: int = 8765,
    host: str = "127.0.0.1",
    demo: bool = False,
    allow_models: bool = False,
):
    """Serve the optional UI and API. --demo runs a local walkthrough in an empty database."""
    try:
        import uvicorn

        from ..api.app import create_app
    except ImportError as exc:
        raise ValueError("Install the [web] extra to use Studio") from exc
    uvicorn.run(
        create_app(database=ctx.obj, demo=demo, allow_models=allow_models),
        host=host,
        port=port,
        access_log=False,
    )
