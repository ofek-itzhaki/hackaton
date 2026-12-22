"""The live services with the demo's parts in their place."""

from sqlalchemy import Engine

from app.core.config import Settings
from app.core.dependencies import Services, build_services
from app.demo.examples import DOCUMENTS, seed_incidents
from app.demo.optics import SimulatedOptics
from app.demo.recorded import RecordedIntegrations
from app.demo.rules import RulesAgent


def build_demo(cfg: Settings, db: Engine) -> Services:
    recorded = cfg.measurements == "recorded"
    measured = RecordedIntegrations() if recorded else None
    deps = build_services(cfg, db, measured=measured, examples=DOCUMENTS)
    if cfg.agent_engine == "rules":
        deps.agent = RulesAgent(deps.knowledge, cfg.agent_step_seconds)
    deps.agent = SimulatedOptics(deps.agent)
    if recorded:
        # The example incidents replay recorded runs.
        seed_incidents(db)
    return deps
