"""The only client of the telemetry MCP server. Read tools only.

async with telemetry.session() as reader:
    writes = await reader.call("servers_compare_writes", at_s=120)
"""

from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

import httpx
from anyio import BrokenResourceError, ClosedResourceError
from mcp import ClientSession, McpError
from mcp.client.streamable_http import streamable_http_client
from mcp.types import Tool
from pydantic import ValidationError

from app.contracts.telemetry import ToolResult
from app.core.errors import Unavailable


class TelemetryError(Unavailable):
    """A read failed. The message is safe to show and to give to the model."""


class TelemetryReset(TelemetryError):
    """The source restarted. What was read so far belongs to a run that is gone."""


class TelemetrySession:
    def __init__(self, client: ClientSession, tools: list[Tool], run_id: str | None):
        self.client = client
        # A tool that does not declare itself read-only cannot be called.
        self.tools = {
            t.name: t for t in tools if t.annotations and t.annotations.readOnlyHint is True
        }
        self.run_id = run_id

    async def call(self, tool: str, **arguments: Any) -> ToolResult:
        if tool not in self.tools:
            raise TelemetryError(f"Unknown read tool: {tool}")
        try:
            raw = await self.client.call_tool(tool, arguments)
        except (McpError, httpx.HTTPError, BrokenResourceError, ClosedResourceError) as exc:
            raise TelemetryError(f"{tool} did not answer") from exc
        if raw.isError:
            # The reason helps the model correct its next call.
            reason = " ".join(c.text for c in raw.content if c.type == "text")[:300]
            raise TelemetryError(f"{tool} rejected the request. {reason}".strip())
        try:
            result = ToolResult.model_validate(raw.structuredContent)
        except ValidationError as exc:
            raise TelemetryError(f"{tool} returned an unexpected format") from exc
        if self.run_id is None:
            self.run_id = result.run_id
        if result.run_id != self.run_id:
            raise TelemetryReset("The telemetry run was reset. Its earlier samples are gone")
        return result


class Telemetry:
    def __init__(self, url: str, timeout_s: float = 10):
        self.url = url
        self.timeout_s = timeout_s

    @asynccontextmanager
    async def connect(self):
        async with httpx.AsyncClient(timeout=self.timeout_s) as http:
            async with streamable_http_client(self.url, http_client=http) as (read, write, _):
                limit = timedelta(seconds=self.timeout_s)
                async with ClientSession(read, write, read_timeout_seconds=limit) as client:
                    await client.initialize()
                    yield client

    @asynccontextmanager
    async def session(self, run_id: str | None = None):
        """Open one per investigation. Pass the run_id of a stored incident to pin it."""
        failure = None
        try:
            async with self.connect() as client:
                session = TelemetrySession(client, (await client.list_tools()).tools, run_id)
                try:
                    yield session
                except Exception as exc:
                    # Raised again below. The transport would wrap it in an ExceptionGroup.
                    failure = exc
        except (ExceptionGroup, McpError, httpx.HTTPError) as exc:
            raise failure or TelemetryError("The telemetry service is unavailable") from exc
        if failure:
            raise failure
