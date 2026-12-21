"""The only client of the lab simulator's component API. GET requests only.

GET {simulator}/api/v1/components/{id} returns one component as the simulator sees it now: its
inventory and the observations of its last sample, the same rows it exports to Loki and
Prometheus. Errors never quote the address, since they reach the model and the screen.
"""

from dataclasses import dataclass
from typing import Any

import httpx


class SimulatorError(Exception):
    """A read failed. The message is safe to show and to give to the model."""


@dataclass(frozen=True)
class Reading:
    run_id: str
    # The simulated second of the sample.
    as_of_s: int
    item: dict[str, Any]

    def rows(self, kind: str) -> list[dict[str, Any]]:
        return [r for r in self.item.get("observations", []) if r.get("kind") == kind]

    def value(self, kind: str) -> Any:
        found = self.rows(kind)
        return found[0]["data"].get("value") if found else None

    def observed_at(self) -> str | None:
        found = self.item.get("observations", [])
        return found[0].get("observed_at") if found else None


class Components:
    def __init__(
        self,
        url: str,
        component: str,
        timeout_s: float = 5,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.url = url.rstrip("/")
        self.component = component
        self.timeout_s = timeout_s
        # Tests pass an in-process simulator. Otherwise httpx opens real connections.
        self.transport = transport

    async def read(self) -> Reading:
        path = f"/api/v1/components/{self.component}"
        try:
            async with httpx.AsyncClient(
                base_url=self.url, timeout=self.timeout_s, transport=self.transport
            ) as client:
                response = await client.get(path)
        except httpx.HTTPError:
            raise SimulatorError("The simulator did not answer") from None
        if response.status_code == 404:
            raise SimulatorError(f"The simulator has no component {self.component}")
        if response.status_code == 503:
            raise SimulatorError("The simulator has no sample yet")
        if response.is_error:
            raise SimulatorError(f"The simulator answered {response.status_code}")
        try:
            body = response.json()
            reading = Reading(body["run_id"], int(body["as_of_s"]), body["item"])
        except (ValueError, KeyError, TypeError):
            raise SimulatorError("The simulator returned an unexpected answer") from None
        model = str(reading.item.get("model") or "")
        if not model.startswith("Dell"):
            # The server would answer for the wrong vendor, or for a switch.
            raise SimulatorError(f"{self.component} is not a Dell server")
        return reading
