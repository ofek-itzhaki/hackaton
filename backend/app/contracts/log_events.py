from typing import Literal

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
    incident_id: str | None = None
