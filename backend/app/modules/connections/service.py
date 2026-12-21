"""The MCP server connected to each discovered component, and the reads through it."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Engine, delete, insert, select

from app.contracts.connections import (
    Component,
    Connection,
    ConnectionProvider,
    DeviceKind,
    DeviceResult,
    Discovered,
    Discovery,
    GrafanaSource,
    MonitoringServer,
    NewConnection,
    NewMonitoringServer,
    Signal,
)
from app.core.config import Settings
from app.core.devices import DeviceError, Devices
from app.core.errors import InvalidInput, NotFound, Unavailable
from app.modules.connections.discovery import LabDiscovery
from app.modules.connections.models import connections, monitoring_servers

READS: dict[Signal, tuple[str, str]] = {
    "logs": ("query_loki_logs", "loki_uid"),
    "metrics": ("query_prometheus", "prometheus_uid"),
    "traces": ("search_tempo_traces", "tempo_uid"),
}

# Visible ASCII only: a header value cannot carry spaces or line breaks.
TOKEN = re.compile(r"[\x21-\x7e]{1,4096}")
MAX_URL = 2000


class ConnectionService:
    def __init__(self, db: Engine, discovery: Discovery, devices: Devices, key: Fernet | None):
        self.db = db
        self.key = key
        self.discovery = discovery
        self.devices = devices

    def monitoring(self) -> list[MonitoringServer]:
        with self.db.connect() as c:
            return [
                MonitoringServer(**row, token_set=bool(row["token"]))
                for row in c.execute(select(monitoring_servers)).mappings()
            ]

    def save_monitoring(self, site: str, new: NewMonitoringServer) -> MonitoringServer:
        values = new.model_dump(exclude={"token"})
        for field in ("url", "mcp_url"):
            if field == "mcp_url" and not (values[field] or "").strip():
                values[field] = None
                continue
            value = _checked_url(values[field])
            if urlsplit(value).query or "@" in urlsplit(value).netloc:
                raise InvalidInput("Use a plain URL without query parameters or credentials")
            values[field] = value
        token = new.token.get_secret_value() if new.token else ""
        encrypted = self._encrypt(token) if token else None
        with self.db.begin() as c:
            c.execute(delete(monitoring_servers).where(monitoring_servers.c.datacenter_id == site))
            c.execute(
                insert(monitoring_servers).values(datacenter_id=site, token=encrypted, **values)
            )
        return MonitoringServer(**values, datacenter_id=site, token_set=bool(token))

    def remove_monitoring(self, site: str) -> None:
        with self.db.begin() as c:
            c.execute(delete(monitoring_servers).where(monitoring_servers.c.datacenter_id == site))

    def grafana_sources(self) -> list[GrafanaSource]:
        found = {(s.url.rstrip("/"), s.loki_uid) for s in self.monitoring()}
        return [GrafanaSource(url=url, loki_uid=uid) for url, uid in sorted(found, key=str)]

    def _monitor(self, site: str) -> tuple[MonitoringServer, str] | None:
        with self.db.connect() as c:
            row = (
                c.execute(
                    select(monitoring_servers).where(monitoring_servers.c.datacenter_id == site)
                )
                .mappings()
                .first()
            )
        if not row:
            return None
        token = self._decrypt(site, row["token"]) if row["token"] else ""
        return MonitoringServer(**row, token_set=bool(token)), token

    async def check_monitoring(self, site: str) -> list[Signal]:
        found = self._monitor(site)
        if not found:
            raise NotFound(site)
        server, token = found
        if not server.mcp_url:
            raise Unavailable(
                "Grafana alerts and logs are read. Add an MCP server URL to let Atlas query it"
            )
        available = await self.devices.available(server.mcp_url, token)
        return [signal for signal, (name, _) in READS.items() if name in available]

    async def read_monitoring(
        self, site: str, signal: Signal, arguments: dict
    ) -> DeviceResult | None:
        found = self._monitor(site)
        if not found:
            return None
        server, token = found
        if not server.mcp_url:
            return None
        name, field = READS[signal]
        uid = getattr(server, field)
        if uid:
            arguments = {**arguments, "datasourceUid": uid}
        try:
            result = await self.devices.call(server.mcp_url, token, name, arguments)
        except DeviceError as exc:
            raise Unavailable(
                f"Grafana could not read {signal}. Check the MCP connection and data source."
            ) from exc
        if token and token in result.model_dump_json():
            raise Unavailable("Grafana returned sensitive output")
        return result

    def _found(self) -> dict[str, Discovered]:
        return {item.id: item for item in self.discovery.components()}

    def _component(self, component_id: str) -> Discovered:
        found = self._found().get(component_id)
        if found is None:
            raise NotFound(component_id)
        return found

    def list(self) -> list[Component]:
        with self.db.connect() as c:
            stored = {row.component_id: row for row in c.execute(select(connections))}
        return [
            Component(**item.model_dump(), connection=_connection(stored.get(item.id)))
            for item in self._found().values()
        ]

    def connect(self, component_id: str, new: NewConnection) -> Component:
        found = self._component(component_id)
        url = _checked_url(new.url)
        # A server without a token keeps an empty column, so no key is needed to store it.
        token = new.token.get_secret_value() if new.token is not None else None
        row = {
            "component_id": component_id,
            "kind": new.kind,
            "url": url,
            "token": self._encrypt(token) if token is not None else "",
            "added_at": datetime.now(UTC).isoformat(),
        }
        with self.db.begin() as c:
            c.execute(delete(connections).where(connections.c.component_id == component_id))
            c.execute(insert(connections).values(**row))
        return Component(
            **found.model_dump(),
            connection=Connection(
                kind=new.kind, url=url, token_set=token is not None, added_at=row["added_at"]
            ),
        )

    def disconnect(self, component_id: str) -> None:
        self._component(component_id)
        with self.db.begin() as c:
            c.execute(delete(connections).where(connections.c.component_id == component_id))

    async def read(
        self,
        component_id: str,
        kind: DeviceKind,
        tool: str,
        arguments: dict,
        trust_unannotated: bool = False,
    ) -> DeviceResult | None:
        self._component(component_id)
        with self.db.connect() as c:
            row = c.execute(
                select(connections).where(connections.c.component_id == component_id)
            ).first()
        if row is None:
            return None
        if row.kind != kind:
            raise InvalidInput(f"{component_id} is connected as {row.kind}, not {kind}")
        token = self._decrypt(component_id, row.token) if row.token else ""
        return await self.devices.call(row.url, token, tool, arguments, trust_unannotated)

    def _encrypt(self, token: str) -> str:
        if not TOKEN.fullmatch(token):
            raise InvalidInput("The token is 1 to 4096 visible characters, without spaces")
        if self.key is None:
            raise Unavailable("Set CONNECTION_KEY in .env to store a token, then start again")
        return self.key.encrypt(token.encode()).decode()

    def _decrypt(self, component_id: str, encrypted: str) -> str:
        try:
            if self.key is None:
                raise InvalidToken
            return self.key.decrypt(encrypted.encode()).decode()
        except InvalidToken as exc:
            # The key changed or is missing. The component reads again once it is reconnected.
            raise Unavailable(
                f"The stored token of {component_id} cannot be read with the current "
                "CONNECTION_KEY. Connect it again"
            ) from exc


def _connection(row) -> Connection | None:
    if row is None:
        return None
    return Connection(kind=row.kind, url=row.url, token_set=bool(row.token), added_at=row.added_at)


def _checked_url(value: str) -> str:
    """Relay calls this address, so it is an http(s) server and carries no credentials."""
    url = value.strip()
    try:
        parts = urlsplit(url)
        # Reading the port raises for one that is not a number.
        host, _port = parts.hostname, parts.port
    except ValueError as exc:
        raise InvalidInput("The URL is not a valid address") from exc
    if len(url) > MAX_URL or parts.scheme not in ("http", "https") or not host:
        raise InvalidInput("The URL starts with http:// or https:// and names a server")
    if parts.username or parts.password or parts.fragment or re.search(r"\s", url):
        raise InvalidInput("The URL has no user name, password, fragment or spaces")
    return url


def build(*, settings: Settings, db: Engine, devices: Devices) -> ConnectionProvider:
    secret = settings.connection_key
    try:
        key = Fernet(secret.get_secret_value()) if secret else None
    except ValueError as exc:
        raise RuntimeError("CONNECTION_KEY is not a Fernet key. See .env.example") from exc
    # LLDP discovery plugs in here, in place of the lab list.
    return ConnectionService(db, LabDiscovery(), devices, key)
