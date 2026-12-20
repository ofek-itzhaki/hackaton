"""Replace this factory in the incidents workstream. See app/contracts/incidents.py."""

from sqlalchemy import Engine

from app.contracts.incidents import IncidentProvider
from app.core.config import Settings


def build(*, settings: Settings, db: Engine) -> IncidentProvider:
    raise RuntimeError(
        "incidents real provider not implemented. Use mock mode or implement app/modules/incidents/service.py"
    )
