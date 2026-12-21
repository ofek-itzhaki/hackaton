"""The MCP server of one Dell server's iDRAC. Read tools only.

Every MCP request needs "Authorization: Bearer <token>". /metrics is open to Prometheus, since
it carries lab measurements and nothing secret.
"""

import hmac
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

from . import api
from .signals import metrics
from .state import Machine

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
At = Annotated[
    str | None,
    Field(
        description="The moment to read, an ISO 8601 time with a zone such as "
        "2026-12-21T08:01:00Z. Empty reads the present.",
        max_length=40,
    ),
]


def build(machine: Machine) -> FastMCP:
    server = FastMCP(
        f"dell-idrac-{machine.server.host_name}",
        instructions="The iDRAC of one Dell server. Every tool only reads.",
        stateless_http=True,
        json_response=True,
        # The console is for the person typing faults. Requests are not worth a line each.
        log_level="WARNING",
        # A person sets the address. The bearer token protects it.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @server.tool(annotations=READ)
    def get_system(at: At = None) -> dict[str, Any]:
        """Power state, CPU usage and the health of each part: fans, temperatures, power
        supplies, memory, storage and network. Read it first, then the part that is not OK."""
        return api.system(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_thermal(at: At = None) -> dict[str, Any]:
        """The speed and health of each fan, and the temperatures with their thresholds."""
        return api.thermal(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_power(at: At = None) -> dict[str, Any]:
        """Each power supply's health and input, the power consumed and the redundancy."""
        return api.power(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_memory(at: At = None) -> dict[str, Any]:
        """The health of each memory module (DIMM)."""
        return api.memory(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_storage(at: At = None) -> dict[str, Any]:
        """The health of each drive and the state of the mirrored boot volume."""
        return api.storage(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_network_ports(at: At = None) -> dict[str, Any]:
        """The link of each network and Fibre Channel port, its link changes in the last five
        minutes, and the switch port the cabling plan connects it to."""
        return api.network_ports(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_cpu_usage(at: At = None) -> dict[str, Any]:
        """CPU usage at the moment and every 15 seconds before it, with the alert threshold."""
        return api.cpu_usage(machine, machine.moment(at))

    @server.tool(annotations=READ)
    def get_lifecycle_log(
        at: At = None,
        limit: Annotated[
            int, Field(ge=1, le=50, description="How many records, newest first")
        ] = 20,
    ) -> dict[str, Any]:
        """The Lifecycle Log up to the moment, newest first: hardware faults, link changes,
        CPU usage over the threshold and power changes, each with its time."""
        return api.lifecycle_log(machine, machine.moment(at), limit)

    return server


def asgi(server: FastMCP, machine: Machine, token: str):
    """The HTTP application: /metrics for Prometheus, everything else behind the token."""
    if not token:
        raise ValueError("A token is required")
    app = server.streamable_http_app()
    expected = f"Bearer {token}".encode()

    async def respond(send, status: int, body: bytes, kind: bytes = b"text/plain") -> None:
        headers = [(b"content-type", kind)]
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    async def guarded(scope, receive, send):
        if scope["type"] == "http":
            if scope["path"] == "/metrics" and scope["method"] == "GET":
                body = metrics(machine).encode()
                return await respond(send, 200, body, b"text/plain; version=0.0.4")
            given = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(given, expected):
                return await respond(send, 401, b"")
        await app(scope, receive, send)

    return guarded
