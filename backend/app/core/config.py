from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT.parent / ".env", extra="ignore")
    database_url: str = f"sqlite:///{ROOT / 'relay.db'}"
    # The offline demo: example incidents, recorded measurements, the rules engine and alerts
    # that name their incident. Off, Relay works only against live systems.
    demo: bool = False
    # recorded replays app/demo/data. live reads the telemetry service. Unset: recorded in the
    # demo, live otherwise. recorded needs DEMO=true.
    measurements: Literal["recorded", "live"] | None = None
    # rules explains with fixed rules, offline. llm asks the language model. Unset: rules in
    # the demo, llm otherwise. rules needs DEMO=true.
    agent_engine: Literal["rules", "llm"] | None = None
    # How long the rules agent shows each check on screen.
    agent_step_seconds: float = Field(default=3, ge=0, le=30)

    telemetry_url: str = "http://127.0.0.1:8100/mcp"
    telemetry_timeout_s: float = Field(default=10, gt=0, le=60)

    # Leave the key empty to use the provider's own sign-in or environment variables.
    llm_api_key: SecretStr | None = None
    llm_model: str = "claude-opus-5-5"
    llm_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    agent_max_turns: int = Field(default=12, ge=1, le=40)
    # One request to the model, and the whole review with all its requests and tools.
    agent_timeout_s: float = Field(default=90, gt=0, le=600)
    agent_review_timeout_s: float = Field(default=300, gt=0, le=1800)

    # Search by meaning in the documents. Without a key, search matches words only.
    embedding_api_key: SecretStr | None = None
    embedding_model: str = "text-embedding-3-small"
    # A section further than this in cosine distance from the query is not close in meaning.
    # Depends on the model. 0 is the same meaning, 1 is unrelated. Measured on the starter
    # documents: a right section is up to 0.72 away, an unrelated question at least 0.75.
    embedding_max_distance: float = Field(default=0.73, ge=0, le=2)

    # An alert of this severity opens an incident. The others are stored for the agent to read.
    jev_api_key: SecretStr | None = None
    incident_severity: str = "critical"
    # An alert joins an incident when the match is at least this sure. The age is measured
    # from the last alert of the incident, or from its resolution. After MATCH_FAR_S, never.
    match_near_s: int = Field(default=600, gt=0)
    match_near_confidence: float = Field(default=0.7, ge=0, le=1)
    match_far_s: int = Field(default=3600, gt=0)
    match_far_confidence: float = Field(default=0.9, ge=0, le=1)

    # Relay polls each Grafana that Devices → Monitoring names, from the backend only.
    # False when working offline.
    grafana_polling: bool = True
    grafana_token: SecretStr | None = None
    grafana_poll_seconds: int = Field(default=10, ge=1, le=300)
    classify_log_events: bool = False

    # Encrypts the tokens of the components' MCP servers in the database. Without it, no
    # token is stored. A Fernet key: 32 random bytes in URL-safe base64.
    connection_key: SecretStr | None = None

    # Optional authentication for alerts sent to the webhook.
    webhook_token: SecretStr | None = None

    snow_enabled: bool = False
    snow_instance: str = Field(default="", pattern=r"^[a-zA-Z0-9-]*$")
    snow_token: SecretStr | None = None
    snow_client_id: str = ""
    snow_client_secret: SecretStr | None = None
    snow_scope: str = "relay_incidents"
    snow_source: str = Field(default="relay", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    snow_groups: dict[
        Literal["network", "server", "ha", "storage"],
        Annotated[str, Field(pattern=r"^[a-fA-F0-9]{32}$")],
    ] = Field(default_factory=dict)

    @model_validator(mode="after")
    def offline_only_in_demo(self) -> "Settings":
        if not self.demo:
            if self.measurements == "recorded":
                raise ValueError("MEASUREMENTS=recorded is part of the demo. Set DEMO=true.")
            if self.agent_engine == "rules":
                raise ValueError("AGENT_ENGINE=rules is part of the demo. Set DEMO=true.")
        if self.measurements is None:
            self.measurements = "recorded" if self.demo else "live"
        if self.agent_engine is None:
            self.agent_engine = "rules" if self.demo else "llm"
        return self
