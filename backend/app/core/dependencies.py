from dataclasses import dataclass

from starlette.requests import Request

from app.contracts.agent import AgentProvider, Report
from app.contracts.incidents import Incident, IncidentProvider
from app.contracts.integrations import IntegrationProvider, Snapshot
from app.contracts.knowledge import KnowledgeProvider
from app.contracts.topology import TopologyProvider
from app.core.archive import Archive
from app.core.llm import LLM
from app.core.telemetry import Telemetry
from app.modules.agent import service as agent
from app.modules.incidents import service as incidents
from app.modules.integrations import service as integrations
from app.modules.knowledge import service as knowledge
from app.modules.topology import service as topology


@dataclass
class Services:
    knowledge: KnowledgeProvider
    incidents: IncidentProvider
    integrations: IntegrationProvider
    topology: TopologyProvider
    agent: AgentProvider
    archive: Archive
    telemetry: Telemetry
    llm: LLM


def build_services(cfg, db) -> Services:
    telemetry = Telemetry(cfg.telemetry_url, cfg.telemetry_timeout_s)
    llm = LLM(cfg)
    known = knowledge.build(settings=cfg, db=db)
    return Services(
        knowledge=known,
        incidents=incidents.build(settings=cfg, db=db),
        integrations=integrations.build(settings=cfg, telemetry=telemetry),
        topology=topology.build(settings=cfg),
        agent=agent.build(settings=cfg, knowledge=known, telemetry=telemetry, llm=llm),
        archive=Archive(db),
        telemetry=telemetry,
        llm=llm,
    )


def services(request: Request) -> Services:
    return request.app.state.services


async def case_file(deps: Services, incident_id: str) -> tuple[Incident, Snapshot, Report]:
    """What every screen shows: the stored case, or a first look when nothing is stored yet."""
    incident = deps.incidents.get(incident_id)
    stored = deps.archive.latest(incident_id)
    snapshot = stored.snapshot if stored else await deps.integrations.snapshot(incident)
    report = stored.report if stored else None
    return incident, snapshot, report or deps.agent.report(incident, snapshot)
