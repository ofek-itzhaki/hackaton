"""Chooses how incidents are explained. Both options implement AgentProvider."""

from collections.abc import Callable

from app.contracts.agent import AgentProvider
from app.contracts.connections import ConnectionProvider
from app.contracts.incidents import Incident, IncidentProvider
from app.contracts.integrations import IntegrationProvider, LogEntry, Snapshot
from app.contracts.knowledge import KnowledgeProvider
from app.contracts.topology import TopologyProvider
from app.core.archive import Archive
from app.core.config import Settings
from app.core.llm import LLM
from app.core.telemetry import Telemetry

from .investigator import LLMAgent
from .rules import RulesAgent


def build(
    *,
    settings: Settings,
    knowledge: KnowledgeProvider,
    telemetry: Telemetry,
    llm: LLM,
    incidents: IncidentProvider,
    archive: Archive,
    topology: TopologyProvider,
    integrations: IntegrationProvider,
    logs: Callable[[Incident, Snapshot], list[LogEntry]],
    connections: ConnectionProvider,
) -> AgentProvider:
    if settings.agent_engine == "rules":
        return RulesAgent(knowledge, settings.agent_step_seconds)
    return LLMAgent(
        settings,
        knowledge,
        telemetry,
        llm,
        incidents,
        archive,
        topology=topology,
        integrations=integrations,
        logs=logs,
        connections=connections,
    )
