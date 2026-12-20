from dataclasses import dataclass
from importlib import import_module

from starlette.requests import Request

from app.contracts.agent import AgentProvider
from app.contracts.incidents import IncidentProvider
from app.contracts.integrations import IntegrationProvider
from app.contracts.knowledge import KnowledgeProvider
from app.contracts.topology import TopologyProvider
from app.mocks.agent import MockAgent
from app.mocks.incidents import MockIncidents
from app.mocks.integrations import MockIntegrations
from app.mocks.knowledge import MockKnowledge
from app.mocks.topology import MockTopology


@dataclass
class Services:
    knowledge: KnowledgeProvider
    incidents: IncidentProvider
    integrations: IntegrationProvider
    topology: TopologyProvider
    agent: AgentProvider


def build_services(cfg, db):
    def provider(name, mock, **deps):
        if getattr(cfg, f"{name}_mode") == "mock":
            return mock(**deps)
        module = import_module(f"app.modules.{name}.service")
        return module.build(settings=cfg, **deps)

    knowledge = provider("knowledge", MockKnowledge, db=db)
    incidents = provider("incidents", MockIncidents, db=db)
    integrations = provider("integrations", MockIntegrations)
    topology = provider("topology", MockTopology)
    agent = provider("agent", MockAgent, knowledge=knowledge)
    if isinstance(agent, MockAgent):
        agent.delay = cfg.mock_step_seconds
    return Services(knowledge, incidents, integrations, topology, agent)


def services(request: Request) -> Services:
    return request.app.state.services
