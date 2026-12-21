"""The only client of the lab simulator's components API. GET requests only.

    GET <api-url>/api/v1/components/<component>

It answers with one item: the server's identity and its latest observations. The API keeps no
history, so every read describes the present. Errors never quote the address, since an error
reaches the model and the screen.
"""

from typing import Any
from urllib.parse import quote

import httpx


class ComponentsError(Exception):
    """A read failed. The message is safe to show and to give to the model."""


class Components:
    def __init__(
        self,
        url: str,
        component: str,
        timeout_s: float = 10,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.url = url.rstrip("/")
        self.component = component
        self.timeout_s = timeout_s
        # Tests pass an in-process API. Otherwise httpx opens real connections.
        self.transport = transport

    async def read(self) -> dict[str, Any]:
        """The response for this server: run_id, as_of_s and item."""
        path = f"/api/v1/components/{quote(self.component, safe='')}"
        async with httpx.AsyncClient(
            base_url=self.url,
            timeout=self.timeout_s,
            transport=self.transport,
            headers={"Accept": "application/json"},
        ) as client:
            try:
                response = await client.get(path)
            except httpx.HTTPError:
                raise ComponentsError("The lab's components API did not answer") from None
        if response.status_code == 404:
            raise ComponentsError(f"The lab knows no component {self.component}")
        if response.status_code == 503:
            raise ComponentsError("The lab has no samples yet. Try again in a few seconds")
        if response.is_error:
            raise ComponentsError(f"The lab's components API answered {response.status_code}")
        try:
            body = response.json()
        except ValueError:
            raise ComponentsError(
                "The lab's components API returned an unexpected answer"
            ) from None
        if not isinstance(body, dict) or not isinstance(body.get("item"), dict):
            raise ComponentsError("The lab's components API returned an unexpected answer")
        item = body["item"]
        # The process serves one Cisco server. Refuse to describe another device as one.
        if item.get("device_type") != "server" or "Cisco" not in str(item.get("model")):
            raise ComponentsError(f"{self.component} is not a Cisco server")
        return body
