"""Chooses how incidents are explained. Both options implement AgentProvider."""

from app.contracts.agent import AgentProvider
from app.contracts.knowledge import KnowledgeProvider
from app.core.config import Settings
from app.core.llm import LLM
from app.core.telemetry import Telemetry

from .rules import RulesAgent


def build(
    *, settings: Settings, knowledge: KnowledgeProvider, telemetry: Telemetry, llm: LLM
) -> AgentProvider:
    if settings.agent_engine == "rules":
        return RulesAgent(knowledge, settings.agent_step_seconds)
    raise NotImplementedError(
        "AGENT_ENGINE=llm needs an LLMAgent. Write it in modules/agent/investigator.py"
    )
