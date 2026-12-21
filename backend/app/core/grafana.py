"""HTTP clients for the Grafana instances that the datacenters' monitoring settings name.

The URLs come from the database and can change while Relay runs, so a client is opened the
first time a URL is polled and kept until shutdown.
"""

from urllib.parse import urlsplit

import httpx
from pydantic import SecretStr

LOCAL = ("127.0.0.1", "localhost", "::1")


class GrafanaClients:
    def __init__(self, token: SecretStr | None):
        self.token = token
        self.open: dict[str, httpx.AsyncClient] = {}

    def get(self, url: str) -> httpx.AsyncClient:
        if url not in self.open:
            self.open[url] = httpx.AsyncClient(base_url=url, headers=self._headers(url), timeout=8)
        return self.open[url]

    def _headers(self, url: str) -> dict[str, str]:
        endpoint = urlsplit(url)
        if (
            endpoint.scheme not in ("http", "https")
            or not endpoint.hostname
            or endpoint.username
            or endpoint.query
            or endpoint.fragment
        ):
            raise ValueError("Use a Grafana HTTP(S) URL without credentials, query or fragment")
        if not self.token:
            return {}
        if endpoint.scheme != "https" and endpoint.hostname not in LOCAL:
            raise ValueError("Use HTTPS for remote authenticated Grafana")
        return {"Authorization": "Bearer " + self.token.get_secret_value()}

    async def close(self) -> None:
        for client in self.open.values():
            await client.aclose()
        self.open.clear()
