"""The only client of the components' MCP servers, such as a switch's or a storage system's.

result = await devices.call(url, token, "a_read_tool", {"interface": "Eth1/1"})

Each call opens one streamable HTTP session with "Authorization: Bearer <token>", checks that
the tool only reads, calls it and closes. The URL and token come from a stored connection,
never from the model. Errors never quote the URL, the token or the server's response headers.
"""

import json
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import httpx
from anyio import BrokenResourceError, ClosedResourceError
from mcp import ClientSession, McpError
from mcp.client.streamable_http import streamable_http_client
from mcp.types import CallToolResult, Tool

from app.contracts.connections import DeviceResult
from app.core.errors import Unavailable

# A result the model can cite as it is. Longer output is cut and marked as truncated.
MAX_RESULT_CHARS = 8000


class DeviceError(Unavailable):
    """A component's MCP server failed or refused. The message is safe to show and to give
    to the model."""


class Devices:
    def __init__(self, timeout_s: float = 10, transport: httpx.AsyncBaseTransport | None = None):
        self.timeout_s = timeout_s
        # Tests pass an in-process server. Otherwise httpx opens real connections.
        self.transport = transport

    @asynccontextmanager
    async def connect(self, url: str, token: str):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with httpx.AsyncClient(
            timeout=self.timeout_s, headers=headers, transport=self.transport
        ) as http:
            async with streamable_http_client(url, http_client=http) as (read, write, _):
                limit = timedelta(seconds=self.timeout_s)
                async with ClientSession(read, write, read_timeout_seconds=limit) as client:
                    await client.initialize()
                    yield client

    async def available(self, url: str, token: str) -> set[str]:
        try:
            async with self.connect(url, token) as client:
                return {t.name for t in await _tools(client) if reads_only(t, False)}
        except (
            ExceptionGroup,
            McpError,
            httpx.HTTPError,
            BrokenResourceError,
            ClosedResourceError,
        ) as exc:
            raise DeviceError(_reason(exc)) from exc

    async def call(
        self,
        url: str,
        token: str,
        tool: str,
        arguments: dict[str, Any],
        trust_unannotated: bool = False,
    ) -> DeviceResult:
        """Calls one read tool. A tool the server marks as writing is never called.

        A tool the server does not annotate at all is called only with `trust_unannotated`,
        which a vendor file sets per function after a person checked that it only reads.
        """
        failure: DeviceError | None = None
        raw: CallToolResult | None = None
        try:
            async with self.connect(url, token) as client:
                try:
                    found = next((t for t in await _tools(client) if t.name == tool), None)
                    if found is None:
                        raise DeviceError(f"The MCP server has no tool named {tool}")
                    if not reads_only(found, trust_unannotated):
                        raise DeviceError(f"{tool} is not declared read-only, so it was not called")
                    raw = await client.call_tool(tool, arguments)
                except DeviceError as exc:
                    # Raised again below. The transport would wrap it in an ExceptionGroup.
                    failure = exc
        except (ExceptionGroup, McpError, httpx.HTTPError) as exc:
            raise failure or DeviceError(_reason(exc)) from exc
        except (BrokenResourceError, ClosedResourceError) as exc:
            raise failure or DeviceError("The MCP server closed the connection") from exc
        if failure:
            raise failure
        assert raw is not None
        return _result(tool, raw)


async def _tools(client: ClientSession) -> list[Tool]:
    # Large Grafana installations can paginate their tool catalog.
    page = await client.list_tools()
    tools = list(page.tools)
    seen = set()
    while page.nextCursor and page.nextCursor not in seen and len(seen) < 10:
        seen.add(page.nextCursor)
        page = await client.list_tools(cursor=page.nextCursor)
        tools.extend(page.tools)
    return tools


def reads_only(tool: Tool, trust_unannotated: bool) -> bool:
    hints = tool.annotations
    if hints and (hints.readOnlyHint is False or hints.destructiveHint is True):
        return False
    if hints and hints.readOnlyHint is True:
        return True
    return trust_unannotated


def _reason(exc: BaseException) -> str:
    for status in _statuses(exc):
        if status in (401, 403):
            return "The MCP server refused the token"
    return "The MCP server did not answer"


def _statuses(exc: BaseException):
    if isinstance(exc, httpx.HTTPStatusError):
        yield exc.response.status_code
    for inner in getattr(exc, "exceptions", ()):
        yield from _statuses(inner)


def _result(tool: str, raw: CallToolResult) -> DeviceResult:
    text = " ".join(c.text for c in raw.content if c.type == "text")
    if raw.isError:
        # The reason helps the model correct its next call.
        raise DeviceError(f"{tool} rejected the request. {text[:300]}".strip())
    if raw.structuredContent is not None:
        dumped = json.dumps(raw.structuredContent)
        if len(dumped) <= MAX_RESULT_CHARS:
            return DeviceResult(data=raw.structuredContent)
        text = dumped
    if len(text) > MAX_RESULT_CHARS:
        return DeviceResult(data=text[:MAX_RESULT_CHARS], truncated=True)
    return DeviceResult(data=text)
