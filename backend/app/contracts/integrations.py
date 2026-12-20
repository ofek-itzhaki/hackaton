from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from .incidents import Incident


class Source(BaseModel):
    name: str
    mode: str
    devices: list[str]


class Sample(BaseModel):
    model_config = ConfigDict(extra="allow")
    t_s: int
    observed_at: str
    probe_a_ms: int
    probe_b_ms: int
    volume_ms: int
    sw01_crc: int
    sw02_crc: int
    cpu_pct: int
    local_wait_ms: int
    sync: str


class Snapshot(BaseModel):
    run_id: str
    samples: list[Sample]
    lldp: list[dict]
    interfaces: list[dict]
    hosts: dict[str, dict]
    gateway: dict
    calls: list[dict] = Field(default_factory=list)


class IntegrationProvider(Protocol):
    def list(self) -> list[Source]: ...
    def snapshot(self, incident: Incident) -> Snapshot: ...
