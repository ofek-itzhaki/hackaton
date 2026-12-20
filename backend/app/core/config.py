from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]
Mode = Literal["mock", "real"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT.parent / ".env", extra="ignore")
    database_url: str = f"sqlite:///{ROOT / 'relay.db'}"
    agent_mode: Mode = "mock"
    incidents_mode: Mode = "mock"
    integrations_mode: Mode = "mock"
    topology_mode: Mode = "mock"
    knowledge_mode: Mode = "mock"
    mock_step_seconds: float = Field(default=0.55, ge=0, le=30)
