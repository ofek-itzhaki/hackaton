"""Replace this factory in the agent workstream. See app/contracts/agent.py."""

from app.contracts.agent import AgentProvider
from app.contracts.knowledge import KnowledgeProvider
from app.core.config import Settings


def build(*, settings: Settings, knowledge: KnowledgeProvider) -> AgentProvider:
    raise RuntimeError(
        "agent real provider not implemented. Use mock mode or implement app/modules/agent/service.py"
    )
