from typing import Literal, Protocol

from pydantic import BaseModel


class LogEvent(BaseModel):
    id: str
    telemetry_run_id: str
    observed_at: str
    source: str
    component: str
    kind: str
    details: dict[str, str | int | float]
    status: Literal["pending", "classified", "failed"]
    category: str | None
    confidence: float | None
    attempts: int
    # The incident its delivery joined. Empty until it is delivered and matched.
    incident_id: str | None = None


class LogEventFeed(Protocol):
    """The collected simulator events and their classification. In modules/integrations."""

    def recent(self, telemetry_run_id: str | None, limit: int) -> list[LogEvent]:
        """Newest first."""
        ...

    def classified(self, categories: tuple[str, ...]) -> list[LogEvent]:
        """Every event classified into one of `categories`, oldest first."""
        ...
