from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Engine
from starlette.requests import Request

from app.contracts.agent import AgentProvider, Report
from app.contracts.connections import ConnectionProvider
from app.contracts.incidents import Incident, IncidentProvider
from app.contracts.integrations import IntegrationProvider, LogEntry, Snapshot
from app.contracts.knowledge import KnowledgeProvider
from app.contracts.log_events import LogEvent, LogEventFeed
from app.contracts.topology import TopologyProvider
from app.core.archive import Archive
from app.core.config import Settings
from app.core.devices import Devices
from app.core.embeddings import Embeddings
from app.core.llm import LLM
from app.core.telemetry import Telemetry
from app.core.ticketing import Ticketing
from app.modules.agent import service as agent
from app.modules.connections import service as connections
from app.modules.incidents import service as incidents
from app.modules.integrations import service as integrations
from app.modules.integrations.log_events import StoredLogEvents
from app.modules.integrations.logs import read_logs
from app.modules.knowledge import service as knowledge
from app.modules.topology import service as topology


@dataclass
class Services:
    ticketing: Ticketing
    knowledge: KnowledgeProvider
    incidents: IncidentProvider
    integrations: IntegrationProvider
    log_events: LogEventFeed
    topology: TopologyProvider
    agent: AgentProvider
    connections: ConnectionProvider
    archive: Archive
    telemetry: Telemetry
    llm: LLM


def build_services(
    cfg: Settings,
    db: Engine,
    *,
    measured: IntegrationProvider | None = None,
    examples: Mapping[str, Path] | None = None,
) -> Services:
    """`measured` replaces the live measurements. `examples` are extra starter documents."""
    telemetry = Telemetry(cfg.telemetry_url, cfg.telemetry_timeout_s)
    llm = LLM(cfg)
    known = knowledge.build(settings=cfg, db=db, embeddings=Embeddings(cfg), examples=examples)
    network = topology.build(settings=cfg)
    cases = incidents.build(settings=cfg, db=db, topology=network, llm=llm)
    devices = connections.build(settings=cfg, db=db, devices=Devices())
    measured = measured or integrations.build(
        settings=cfg, telemetry=telemetry, connections=devices
    )
    archive = Archive(db)
    return Services(
        ticketing=Ticketing(cfg, cases),
        knowledge=known,
        incidents=cases,
        integrations=measured,
        log_events=StoredLogEvents(db),
        topology=network,
        agent=agent.build(
            settings=cfg,
            knowledge=known,
            telemetry=telemetry,
            llm=llm,
            incidents=cases,
            archive=archive,
            topology=network,
            integrations=measured,
            logs=read_logs,
            connections=devices,
        ),
        connections=devices,
        archive=archive,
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


def log_events_with_incidents(
    deps: Services, telemetry_run_id: str | None, limit: int
) -> list[LogEvent]:
    """Newest first. A classified event delivered as an alert names the incident it joined."""
    rows = deps.log_events.recent(telemetry_run_id, limit)
    joined = deps.incidents.delivered([row.id for row in rows])
    return [row.model_copy(update={"incident_id": joined.get(row.id)}) for row in rows]
