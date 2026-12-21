"""The MCP server of one Cisco server's CIMC. Read tools only.

Every request needs "Authorization: Bearer <token>". Each tool reads the lab's components API
now: it keeps no history, so every answer carries the simulated second it describes.
"""

import hmac
from collections.abc import Callable
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from . import api
from .components import Components, ComponentsError

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)


async def answer(lab: Components, view: Callable[[dict[str, Any]], dict[str, Any]]) -> dict:
    try:
        return view(await lab.read())
    except ComponentsError as exc:
        # The message never names the API's address.
        raise ToolError(str(exc)) from None


def build(lab: Components) -> FastMCP:
    server = FastMCP(
        f"cisco-cimc-{lab.component}",
        instructions="The CIMC of one Cisco UCS C-Series server. Every tool only reads.",
        stateless_http=True,
        json_response=True,
        log_level="WARNING",
        # A person sets the address. The bearer token protects it.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @server.tool(annotations=READ)
    async def get_system() -> dict[str, Any]:
        """Power state, overall health and the parts that failed, with the model, rack,
        management address and operating system. Read it first."""
        return await answer(lab, api.system)

    @server.tool(annotations=READ)
    async def get_hardware() -> dict[str, Any]:
        """The health of each monitored part: fans, power supplies, disks and memory modules."""
        return await answer(lab, api.hardware)

    @server.tool(annotations=READ)
    async def get_network_ports() -> dict[str, Any]:
        """The link of each port, VIC, Fibre Channel HBA and CIMC, with the switch port it is
        cabled to and the operating system's counters."""
        return await answer(lab, api.network_ports)

    @server.tool(annotations=READ)
    async def get_performance() -> dict[str, Any]:
        """CPU usage, the time a write of the service takes, and the operating system's local
        wait, runnable tasks and memory usage."""
        return await answer(lab, api.performance)

    return server


def asgi(server: FastMCP, token: str):
    """The HTTP application, with every request behind the token."""
    if not token:
        raise ValueError("A token is required")
    app = server.streamable_http_app()
    expected = f"Bearer {token}".encode()

    async def guarded(scope, receive, send):
        if scope["type"] == "http":
            given = dict(scope["headers"]).get(b"authorization", b"")
            if not hmac.compare_digest(given, expected):
                await send({"type": "http.response.start", "status": 401, "headers": []})
                await send({"type": "http.response.body", "body": b""})
                return
        await app(scope, receive, send)

    return guarded
