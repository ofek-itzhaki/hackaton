import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.checks import Check, Health, run_checks
from app.core.config import Settings
from app.core.database import database, metadata
from app.core.dependencies import build_services
from app.core.errors import InvalidInput, NotFound, Unavailable
from app.demo.wiring import build_demo
from app.modules.agent import router as agent
from app.modules.connections import router as connections
from app.modules.incidents import router as incidents
from app.modules.incidents.polling import poll_alerts
from app.modules.integrations import router as integrations
from app.modules.integrations.grafana import read_changes
from app.modules.integrations.log_events import poll_events
from app.modules.knowledge import router as knowledge
from app.modules.knowledge.embedding import embed
from app.modules.topology import router as topology


def create_app(settings: Settings | None = None):
    cfg = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine = database(cfg)
        try:
            if engine.dialect.name == "sqlite":
                metadata.create_all(engine)
            app.state.settings = cfg
            app.state.db = engine
            build = build_demo if cfg.demo else build_services
            app.state.services = build(cfg, engine)
            known = app.state.services.knowledge
            known.seed()
            if waiting := known.waiting():
                # Embedding can take a while. The server answers meanwhile.
                app.state.embedding = threading.Thread(
                    target=embed, args=(known, waiting), daemon=True
                )
                app.state.embedding.start()
            deps = app.state.services
            async with poll_alerts(cfg, engine, deps, read_changes) as clients:
                sources = deps.connections.grafana_sources
                async with poll_events(clients, cfg, engine, deps.llm, sources):
                    yield
        finally:
            if started := getattr(app.state, "services", None):
                await started.llm.close()
            engine.dispose()

    api = FastAPI(title="Relay", version="0.1.0", lifespan=lifespan)
    for module in [agent, knowledge, topology, integrations, incidents, connections]:
        api.include_router(module.router, prefix="/api")

    @api.get("/api/health")
    def health() -> Health:
        return Health(
            status="ok",
            measurements=cfg.measurements,
            agent_engine=cfg.agent_engine,
            demo=cfg.demo,
        )

    @api.get("/api/readiness")
    async def readiness(request: Request) -> list[Check]:
        deps = request.app.state.services
        return await run_checks(
            cfg, request.app.state.db, deps.telemetry, deps.llm, metrics=deps.integrations.check
        )

    @api.exception_handler(Unavailable)
    async def unavailable(request: Request, exc: Unavailable):
        return JSONResponse({"detail": str(exc)}, status_code=503)

    @api.exception_handler(NotFound)
    async def missing(request: Request, exc: NotFound):
        return JSONResponse({"detail": "Unknown identifier"}, status_code=404)

    @api.exception_handler(RequestValidationError)
    async def malformed(request: Request, exc: RequestValidationError):
        # The default answer quotes the rejected body, which can hold a token. Say where and why.
        fields = ("type", "loc", "msg")
        detail = [{key: e[key] for key in fields if key in e} for e in exc.errors()]
        return JSONResponse({"detail": detail}, status_code=422)

    @api.exception_handler(InvalidInput)
    async def invalid(request: Request, exc: InvalidInput):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    return api


app = create_app()
