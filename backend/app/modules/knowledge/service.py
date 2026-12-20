"""Replace this factory in the knowledge workstream. See app/contracts/knowledge.py."""

from sqlalchemy import Engine

from app.contracts.knowledge import KnowledgeProvider
from app.core.config import Settings


def build(*, settings: Settings, db: Engine) -> KnowledgeProvider:
    raise RuntimeError(
        "knowledge real provider not implemented. Use mock mode or implement app/modules/knowledge/service.py"
    )
