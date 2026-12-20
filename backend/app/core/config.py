from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT.parent / ".env", extra="ignore")
    database_url: str = f"sqlite:///{ROOT / 'relay.db'}"
    # recorded replays app/data. live reads the telemetry service.
    measurements: Literal["recorded", "live"] = "recorded"
    # rules explains with fixed rules, offline. llm asks the language model.
    agent_engine: Literal["rules", "llm"] = "rules"
    # How long the rules agent shows each check on screen.
    agent_step_seconds: float = Field(default=3, ge=0, le=30)

    telemetry_url: str = "http://127.0.0.1:8100/mcp"
    telemetry_timeout_s: float = Field(default=10, gt=0, le=60)

    # Leave the key empty to use the provider's own sign-in or environment variables.
    llm_api_key: SecretStr | None = None
    llm_model: str = "claude-opus-5-5"
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    agent_max_turns: int = Field(default=12, ge=1, le=40)
    agent_timeout_s: float = Field(default=90, gt=0, le=600)

    # When set, Grafana must send "Authorization: Bearer <token>".
    webhook_token: SecretStr | None = None
