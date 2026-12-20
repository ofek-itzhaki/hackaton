"""Chooses where measurements come from. Both options implement IntegrationProvider."""

from app.contracts.integrations import IntegrationProvider
from app.core.config import Settings
from app.core.telemetry import Telemetry

from .live import LiveIntegrations
from .recorded import RecordedIntegrations


def build(*, settings: Settings, telemetry: Telemetry) -> IntegrationProvider:
    if settings.measurements == "recorded":
        return RecordedIntegrations()
    return LiveIntegrations(telemetry)
