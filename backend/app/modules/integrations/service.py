"""Connects the live measurements. They implement IntegrationProvider."""

from app.contracts.connections import ConnectionProvider
from app.contracts.integrations import IntegrationProvider
from app.core.config import Settings
from app.core.grafana import GrafanaClients
from app.core.telemetry import Telemetry

from .live import LiveIntegrations
from .metrics import MetricSource


def build(
    *, settings: Settings, telemetry: Telemetry, connections: ConnectionProvider
) -> IntegrationProvider:
    metrics = MetricSource(connections, lambda: GrafanaClients(settings.grafana_token))
    return LiveIntegrations(telemetry, metrics=metrics)
