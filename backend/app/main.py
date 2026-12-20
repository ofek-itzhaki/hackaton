from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.config import Settings
from app.core.database import database
from app.core.dependencies import build_services
from app.modules.agent import router as agent
from app.modules.incidents import router as incidents
from app.modules.incidents.models import metadata as incident_tables
from app.modules.integrations import router as integrations
from app.modules.knowledge import router as knowledge
from app.modules.knowledge.models import metadata as knowledge_tables
from app.modules.topology import router as topology


def create_app(settings: Settings | None = None):
    cfg = settings or Settings()

    @asynccontextmanager
    async def lifespan(app):
        engine = database(cfg)
        try:
            if engine.dialect.name == "sqlite":
                for tables in [knowledge_tables, incident_tables]:
                    tables.create_all(engine)
            app.state.settings = cfg
            app.state.services = build_services(cfg, engine)
            if cfg.knowledge_mode == "mock":
                app.state.services.knowledge.seed()
            yield
        finally:
            engine.dispose()

    api = FastAPI(title="Relay", version="0.1.0", lifespan=lifespan)
    for module in [agent, knowledge, topology, integrations, incidents]:
        api.include_router(module.router, prefix="/api")

    @api.get("/api/health")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            **{k: v for k, v in cfg.model_dump().items() if k.endswith("_mode")},
        }

    @api.exception_handler(KeyError)
    async def missing(request: Request, exc: KeyError):
        return JSONResponse({"detail": "Unknown identifier"}, status_code=404)

    @api.exception_handler(ValueError)
    async def invalid(request: Request, exc: ValueError):
        return JSONResponse({"detail": "Invalid input"}, status_code=422)

    return api


app = create_app()
