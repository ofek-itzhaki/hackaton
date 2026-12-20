"""Replace this factory in the integrations workstream. See app/contracts/integrations.py."""

from app.contracts.integrations import IntegrationProvider
from app.core.config import Settings


def build(*, settings: Settings) -> IntegrationProvider:
    raise RuntimeError(
        "integrations real provider not implemented. Use mock mode or implement app/modules/integrations/service.py"
    )
