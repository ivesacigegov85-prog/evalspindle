"""Loopback-first service. Executable adapters, arbitrary hosts and keys are CLI-only."""

from __future__ import annotations

import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import __version__
from ..benchmarks.catalog import builtin, catalog
from ..core.analysis import Analysis, Scenario, analyze
from ..core.definitions import MAX_DEFINITION_BYTES, dump_suite, parse_suite
from ..core.divergence import regression_details
from ..core.metrics import check_gate
from ..core.models import BUILTINS, AgentSpec, Gate, Id, Plan, Strict, Suite, Text, digest
from ..core.pricing import PRICES
from ..core.reliability import RepeatPolicy, StabilityReport, diagnose_stability
from ..core.report import Report, compare_reports
from ..core.safety import PolicyViolation, Redactor
from ..reports.decision import decision_markdown
from ..reports.export import EXTENSIONS, MIMES, render
from ..storage.database import RunConflict, Store
from .demo import seed
from .jobs import Jobs


class SuiteEntry(Strict):
    id: Id
    version: Id
    suite: Suite


class PromptEntry(Strict):
    name: Id
    version: Id
    text: Text


class Definition(Strict):
    text: str


class Launch(Strict):
    plan: Plan
    approval: str | None = None
    resume: Id | None = None


class Comparison(Strict):
    before: Id
    after: Id
    base: Id | None = None
    candidate: Id | None = None
    gate: Gate = Field(default_factory=Gate)


class AnalysisRequest(Comparison):
    scenario: Scenario = Field(default_factory=Scenario)


def safe_content(data: dict) -> dict:
    if Redactor().clean(data) != data:
        raise PolicyViolation("Remove sensitive fields before saving")
    return data


def create_app(
    database: str | None = None,
    *,
    store: Store | None = None,
    demo: bool = False,
    allow_models: bool = False,
    static_path: Path | None = None,
) -> FastAPI:
    db = store or Store(database)
    jobs = Jobs(db, allow_models)

    @asynccontextmanager
    async def lifespan(_):
        try:
            if demo:
                await asyncio.to_thread(seed, db)
            yield
        finally:
            jobs.close()
            if store is None:
                db.close()

    app = FastAPI(
        title="EvalSpindle",
        version=__version__,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"]
    )

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if request.method not in {"GET", "HEAD"}:
            origin = request.headers.get("origin")
            if origin and origin != f"{request.url.scheme}://{request.headers.get('host')}":
                return JSONResponse({"detail": "Cross-origin request denied"}, status_code=403)
            if request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Cross-site request denied"}, status_code=403)
            length = request.headers.get("content-length", "")
            if not length.isdecimal() or int(length) > MAX_DEFINITION_BYTES:
                return JSONResponse({"detail": "Body limit is 2 MB"}, status_code=413)
            if (
                int(length)
                and request.headers.get("content-type", "").split(";")[0] != "application/json"
            ):
                return JSONResponse({"detail": "Use application/json"}, status_code=415)
        result = await call_next(request)
        result.headers["X-Content-Type-Options"] = "nosniff"
        result.headers["Referrer-Policy"] = "no-referrer"
        result.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        if request.url.path.startswith("/api/"):
            result.headers["Cache-Control"] = "no-store"
        return result

    @app.exception_handler(RequestValidationError)
    async def invalid(_, error: RequestValidationError):
        problems = [
            {"field": ".".join(str(p) for p in e["loc"]), "message": e["msg"]}
            for e in error.errors()[:10]
        ]
        return JSONResponse(
            {"detail": "Check the submitted fields", "errors": Redactor().clean(problems)},
            status_code=422,
        )

    @app.exception_handler(KeyError)
    async def missing(_, error):
        return JSONResponse({"detail": "Record not found"}, status_code=404)

    @app.exception_handler(PolicyViolation)
    async def forbidden(_, error):
        return JSONResponse({"detail": str(error)}, status_code=403)

    @app.exception_handler(RunConflict)
    async def conflict(_, error):
        return JSONResponse({"detail": str(error)}, status_code=409)

    @app.exception_handler(ValueError)
    async def bad(_, error):
        return JSONResponse({"detail": Redactor().text(str(error))[:600]}, status_code=422)

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "version": __version__,
            "database": "PostgreSQL" if db.postgres else "SQLite",
            "allow_models": allow_models,
            "exposure": db.exposure(),
            "formats": list(EXTENSIONS),
        }

    @app.get("/api/agents")
    def agents() -> dict:
        defaults = [AgentSpec.local(name).model_dump(mode="json") for name in BUILTINS]
        presets = [
            {"adapter": a, "model": m, "price": p.model_dump(mode="json")}
            for (a, m), p in PRICES.items()
        ]
        return {
            "local": defaults,
            "saved": [r["data"] for r in db.items("agent")],
            "models": presets,
            "integrations": [
                "openai",
                "openai-agents",
                "anthropic",
                "gemini",
                "ollama",
                "compatible",
                "python",
                "command",
            ],
        }

    @app.post("/api/agents", status_code=201)
    def save_agent(agent: AgentSpec) -> dict:
        if agent.name in BUILTINS:
            raise RunConflict("Choose a unique agent name")
        jobs.preview(Plan(suite=builtin("starter"), agents=[agent]))
        return db.put(
            "agent", agent.name, agent.revision, safe_content(agent.model_dump(mode="json"))
        )

    @app.get("/api/prompts")
    def prompts() -> list[dict]:
        return db.items("prompt")

    @app.post("/api/prompts", status_code=201)
    def save_prompt(prompt: PromptEntry) -> dict:
        return db.put(
            "prompt",
            prompt.name,
            prompt.version,
            safe_content({"text": prompt.text, "hash": digest(prompt.text)}),
        )

    @app.get("/api/suites")
    def suites() -> list[dict]:
        rows = [{**item, "version": "1", "source": "builtin"} for item in catalog()]
        for record in db.items("suite"):
            data = record["data"]
            rows.append(
                {
                    "id": record["name"],
                    "version": record["version"],
                    "source": "local",
                    "name": data["name"],
                    "count": len(data["tasks"]),
                    "categories": sorted({t["category"] for t in data["tasks"]}),
                }
            )
        return rows

    @app.post("/api/parse")
    def parse(payload: Definition) -> Suite:
        return parse_suite(payload.text)

    @app.post("/api/suites", status_code=201)
    def save_suite(entry: SuiteEntry) -> dict:
        if entry.id in {v["id"] for v in catalog()} | {t.id for t in builtin().tasks}:
            raise RunConflict("Built-in names are reserved")
        jobs.engine.registry.validate(Plan(suite=entry.suite))
        return db.put(
            "suite", entry.id, entry.version, safe_content(entry.suite.model_dump(mode="json"))
        )

    def resolve(name: str, version: str) -> Suite:
        if version == "1":
            try:
                return builtin(name)
            except ValueError:
                pass
        return Suite.model_validate(db.item("suite", name, version))

    @app.get("/api/suites/{name}")
    def suite(name: Id, version: Id = "1") -> Suite:
        return resolve(name, version)

    @app.get("/api/suites/{name}/download")
    def download_suite(
        name: Id, version: Id = "1", fmt: Literal["yaml", "json"] = "yaml"
    ) -> Response:
        return Response(
            dump_suite(resolve(name, version), fmt),
            media_type=f"application/{fmt}",
            headers={"Content-Disposition": f'attachment; filename="{name}-{version}.{fmt}"'},
        )

    @app.post("/api/quote")
    def preview(plan: Plan) -> dict:
        return jobs.preview(plan)

    @app.post("/api/runs", status_code=202)
    def run(body: Launch) -> dict:
        uid = jobs.submit(body.plan, body.approval, body.resume)
        return {"id": uid, "total": body.plan.total}

    @app.get("/api/runs")
    def history(
        limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0)
    ) -> list[dict]:
        return db.recent(limit, offset)

    @app.get("/api/runs/{run_id}/progress")
    def progress(run_id: Id) -> dict:
        return jobs.status(run_id)

    @app.post("/api/runs/{run_id}/pause", status_code=202)
    def pause(run_id: Id) -> dict:
        jobs.pause(run_id)
        return {"id": run_id, "status": "pausing"}

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: Id, lite: bool = False) -> dict:
        report = Report.read(db, run_id)
        if lite:
            return report.model_dump(
                mode="json", exclude={"results": {"__all__": {"events", "snapshot"}}}
            )
        return report.model_dump(mode="json")

    @app.get("/api/runs/{run_id}/stability")
    def task_stability(
        run_id: Id,
        agent: Id | None = None,
        min_repeats: int = Query(2, ge=2, le=1000),
        max_flaky: int = Query(0, ge=0, le=50000),
        min_agreement: float = Query(0, ge=0, le=1),
    ) -> StabilityReport:
        """Inspect a completed run without contacting an agent or running a tool."""
        policy = RepeatPolicy(
            min_repeats=min_repeats, max_flaky=max_flaky, min_agreement=min_agreement
        )
        return diagnose_stability(Report.read(db, run_id), agent, policy=policy)

    @app.get("/api/runs/{run_id}/trials/{agent}/{task_id}/{trial}")
    def get_trial(run_id: Id, agent: Id, task_id: Id, trial: int) -> dict:
        return jobs.engine.replay(run_id, agent, task_id, trial).model_dump(mode="json")

    @app.get("/api/runs/{run_id}/reports/{fmt}")
    def get_report(run_id: Id, fmt: str) -> Response:
        if fmt not in EXTENSIONS:
            raise HTTPException(status_code=404, detail="Unknown format")
        report = Report.read(db, run_id)
        data = render(report, fmt)
        return Response(
            data,
            media_type=MIMES[fmt],
            headers={
                "Content-Disposition": f'attachment; filename="evalspindle-{run_id}.{EXTENSIONS[fmt]}"'
            },
        )

    def reports(req: Comparison) -> tuple[Report, Report]:
        if (
            db.get(req.before)["status"] != "completed"
            or db.get(req.after)["status"] != "completed"
        ):
            raise RunConflict("Both experiments must have completed")
        a = Report.read(db, req.before)
        b = a if req.before == req.after else Report.read(db, req.after)
        return a, b

    @app.post("/api/compare")
    def compare_runs(req: Comparison) -> dict:
        a, b = reports(req)
        a.require_complete()
        if b is not a:
            b.require_complete()
        diff = compare_reports(a, b, req.base, req.candidate)
        gate = check_gate(b.summary["agents"][diff["candidate"]], req.gate, diff)
        losses = regression_details(a.results, b.results, diff)
        return {**diff, "gate": gate, "losses": [loss.model_dump() for loss in losses]}

    @app.post(
        "/api/analysis",
        response_model=Analysis,
        responses={200: {"content": {"text/markdown": {"schema": {"type": "string"}}}}},
    )
    def analysis(
        req: AnalysisRequest, fmt: Literal["json", "markdown"] = "json"
    ) -> Analysis | Response:
        a, b = reports(req)
        result = analyze(a, b, req.base, req.candidate, gate=req.gate, scenario=req.scenario)
        if fmt == "markdown":
            return Response(
                decision_markdown(result),
                media_type="text/markdown",
                headers={"Content-Disposition": 'attachment; filename="evalspindle-decision.md"'},
            )
        return result

    static = static_path or Path(__file__).resolve().parents[1] / "static"
    if (static / "index.html").is_file():
        app.mount("/", StaticFiles(directory=str(static), html=True), name="studio")
    else:

        @app.get("/", include_in_schema=False)
        def setup() -> dict:
            return {
                "message": "API is ready. Build the UI with pnpm --dir web build or use a wheel that includes Studio.",
                "schema": "/api/openapi.json",
            }

    return app


def from_env() -> FastAPI:
    return create_app(
        demo=os.getenv("EVALSPINDLE_DEMO") == "1",
        allow_models=os.getenv("EVALSPINDLE_ALLOW_MODELS") == "1",
    )
