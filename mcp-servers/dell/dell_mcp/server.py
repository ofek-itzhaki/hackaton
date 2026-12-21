"""The MCP server of one Dell server in the lab. Read tools only.

It reads the server from the lab simulator's component API, as an iDRAC would report it. Every
request needs "Authorization: Bearer <token>". Every tool takes at_s, a simulated second of the
current run, to read a moment this server kept. Without it, it reads the simulator now.
"""

import asyncio
import hmac
import logging
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

from . import views
from .components import Components, Reading, SimulatorError
from .history import History

READ = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
# The simulator samples every 10 simulated seconds, 5 real seconds at its default speed.
POLL_EVERY_S = 2
AtS = Annotated[
    int | None,
    Field(
        ge=0,
        description="A simulated second of the current lab run, such as the time of the fault. "
        "Empty reads the present.",
    ),
]


async def poll(components: Components, history: History) -> Reading:
    reading = await components.read()
    history.add(reading)
    return reading


async def keep_polling(components: Components, history: History) -> None:
    """Keeps the samples that at_s and the change list need. A failed read is skipped."""
    failing = False
    while True:
        try:
            await poll(components, history)
            failing = False
        except SimulatorError as exc:
            if not failing:
                logging.warning("Reading the simulator failed: %s", exc)
            failing = True
        await asyncio.sleep(POLL_EVERY_S)


def build(components: Components, history: History) -> FastMCP:
    server = FastMCP(
        "dell-server",
        instructions="One Dell server of the lab, as its iDRAC reports it. Every tool only reads.",
        stateless_http=True,
        json_response=True,
        log_level="WARNING",
        # A person sets the address. The bearer token protects it.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    async def answer(at_s: int | None, view: Callable[[Reading], dict[str, Any]]):
        try:
            reading = await poll(components, history) if at_s is None else history.at(at_s)
        except (SimulatorError, ValueError) as exc:
            # The reason helps the caller choose what to read next. It names no address.
            raise ToolError(str(exc)) from None
        return view(reading)

    @server.tool(annotations=READ)
    async def get_system(at_s: AtS = None) -> dict[str, Any]:
        """Model, rack, management port, power state, CPU usage and the health of the hardware
        and the network ports. Read it first."""
        return await answer(at_s, views.system)

    @server.tool(annotations=READ)
    async def get_hardware(at_s: AtS = None) -> dict[str, Any]:
        """The health of each measured hardware part: fan, power supply, disk and DIMM."""
        return await answer(at_s, views.hardware)

    @server.tool(annotations=READ)
    async def get_network_ports(at_s: AtS = None) -> dict[str, Any]:
        """The link of each cabled port, network, Fibre Channel and iDRAC, the device and port
        at its other end, and its link changes in the last minute."""
        return await answer(at_s, lambda r: views.network_ports(r, history))

    @server.tool(annotations=READ)
    async def get_cpu_usage(at_s: AtS = None) -> dict[str, Any]:
        """CPU usage at the moment and in the samples before it, with the 90% threshold."""
        return await answer(at_s, lambda r: views.cpu_usage(r, history))

    @server.tool(annotations=READ)
    async def get_changes(
        at_s: AtS = None,
        limit: Annotated[int, Field(ge=1, le=50, description="How many, newest first")] = 20,
    ) -> dict[str, Any]:
        """What changed up to the moment, newest first: power, links, hardware parts and CPU
        over the threshold, each with its simulated second."""
        return await answer(at_s, lambda r: views.changes(history, r.as_of_s, limit))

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
