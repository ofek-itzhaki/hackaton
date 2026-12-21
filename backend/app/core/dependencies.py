from dataclasses import dataclass

from sqlalchemy import Select, select
from starlette.requests import Request

from app.contracts.agent import AgentProvider, Report
from app.contracts.connections import ConnectionProvider
from app.contracts.incidents import Incident, IncidentProvider
from app.contracts.integrations import IntegrationProvider, LogEntry, Snapshot
from app.contracts.knowledge import KnowledgeProvider
from app.contracts.topology import TopologyProvider
from app.core.archive import Archive
from app.core.devices import Devices
from app.core.embeddings import Embeddings
from app.core.llm import LLM
from app.core.telemetry import Telemetry
from app.modules.agent import service as agent
from app.modules.connections import service as connections
from app.modules.incidents import service as incidents
from app.modules.incidents.models import alerts
from app.modules.integrations import service as integrations
from app.modules.integrations.logs import read_logs
from app.modules.integrations.models import log_events
from app.modules.knowledge import service as knowledge
from app.modules.topology import service as topology


@dataclass
class Services:
    log_feed: Select
    knowledge: KnowledgeProvider
    incidents: IncidentProvider
    integrations: IntegrationProvider
    topology: TopologyProvider
    agent: AgentProvider
    connections: ConnectionProvider
    archive: Archive
    telemetry: Telemetry
    llm: LLM


def build_services(cfg, db) -> Services:
    telemetry = Telemetry(cfg.telemetry_url, cfg.telemetry_timeout_s)
    llm = LLM(cfg)
    known = knowledge.build(settings=cfg, db=db, embeddings=Embeddings(cfg))
    network = topology.build(settings=cfg)
    return Services(
        # A classified delivery uses its log id as the alert primary key. Read the
        # current assignment here so a warning linked later never goes stale.
        log_feed=select(
            log_events, alerts.c.incident_id, alerts.c.id.label("delivery_id")
        ).select_from(log_events.outerjoin(alerts, log_events.c.id == alerts.c.id)),
        knowledge=known,
        incidents=incidents.build(settings=cfg, db=db, topology=network, llm=llm),
        integrations=integrations.build(settings=cfg, telemetry=telemetry),
        topology=network,
        agent=agent.build(settings=cfg, knowledge=known, telemetry=telemetry, llm=llm),
        connections=connections.build(settings=cfg, db=db, devices=Devices()),
        archive=Archive(db),
        telemetry=telemetry,
        llm=llm,
    )


def services(request: Request) -> Services:
    return request.app.state.services


def case_file(deps: Services, incident_id: str) -> tuple[Incident, Snapshot, Report]:
    """What every screen shows: the stored case, or a first look when nothing is stored yet."""
    incident = deps.incidents.get(incident_id)
    stored = deps.archive.latest(incident_id)
    snapshot = stored.snapshot if stored else deps.integrations.preview(incident)
    report = stored.report if stored else None
    return incident, snapshot, report or deps.agent.report(incident, snapshot)


async def infrastructure_logs(deps: Services) -> list[LogEntry]:
    """Every datacenter together, newest first. Reads the stored cases."""
    entries = []
    for incident in deps.incidents.list():
        _, stored, _ = case_file(deps, incident.id)
        entries += read_logs(incident, stored)
    return sorted(entries, key=lambda e: e.observed_at, reverse=True)
