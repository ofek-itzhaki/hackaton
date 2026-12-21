"""Stand-ins that exercise the real clients: recorded telemetry and a scripted model.

`recorded_telemetry("network")` answers the calls listed in scripts/telemetry.py.
`scripted_llm(cfg, turns)` returns an LLM that replays `turns`, and the requests it received.
`scripted_embeddings(cfg)` returns embeddings in which texts that share words are close.
`device_server(token)` runs a component's MCP server in the test and returns the client for it.
"""

import json
import re
import zlib
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import httpx2
from mcp.server.fastmcp import FastMCP
from mcp.server.lowlevel import Server
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations

from app.core.config import Settings
from app.core.devices import Devices
from app.core.embeddings import Embeddings
from app.core.llm import LLM
from app.core.telemetry import Telemetry
from app.modules.agent.tools import ToolContext, registry
from app.modules.integrations.logs import read_logs

RECORDING = json.loads((Path(__file__).parent / "fixtures/telemetry.json").read_text())


LAST_S = max(args["at_s"] for _, args, _ in RECORDING["cases"]["network"])


def _key(tool, arguments):
    return tool, json.dumps(arguments, sort_keys=True)


class RecordedTelemetry(Telemetry):
    def __init__(self, case: str):
        super().__init__("http://recorded.test/mcp")
        self.answers = {_key(tool, args): result for tool, args, result in RECORDING["cases"][case]}

    @asynccontextmanager
    async def connect(self):
        server = Server("recorded")

        @server.list_tools()
        async def tools():
            return [Tool.model_validate(tool) for tool in RECORDING["tools"]]

        @server.call_tool(validate_input=False)
        async def call(name, arguments):
            # Without a time the reading is the present, which is the end of the recording.
            answer = self.answers.get(_key(name, {"at_s": LAST_S, **arguments}))
            if answer is None:
                text = f"Not recorded: {name} {arguments}. Add it to scripts/telemetry.py"
                return CallToolResult(isError=True, content=[TextContent(type="text", text=text)])
            return CallToolResult(content=[], structuredContent=answer)

        async with create_connected_server_and_client_session(server) as client:
            yield client


def recorded_telemetry(case: str) -> Telemetry:
    return RecordedTelemetry(case)


def use_tool(name: str, **arguments) -> dict:
    block = {"type": "tool_use", "id": "toolu_" + name, "name": name, "input": arguments}
    return {"content": [block], "stop_reason": "tool_use"}


def answer(value: dict) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(value)}], "stop_reason": "end_turn"}


def scripted_llm(cfg: Settings, turns: list[dict]) -> tuple[LLM, list[dict]]:
    requests, left = [], iter(turns)

    def respond(request):
        requests.append(json.loads(request.content))
        usage = {"input_tokens": 1, "output_tokens": 1}
        head = {"id": "msg_test", "type": "message", "role": "assistant", "model": cfg.llm_model}
        return httpx2.Response(200, json={**head, "usage": usage, **next(left)})

    cfg = cfg.model_copy(update={"llm_api_key": cfg.llm_api_key or _TEST_KEY})
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(respond))
    return LLM(cfg, http_client=client), requests


_TEST_KEY = Settings(_env_file=None, llm_api_key="test").llm_api_key


def word_vector(text: str, size: int = 64) -> list[float]:
    """Counts the words of a text in `size` buckets. Texts that share words point the same way."""
    vector = [0.0] * size
    for word in re.findall(r"[\w-]{2,}", text.casefold()):
        vector[zlib.crc32(word.encode()) % size] += 1
    return vector


def scripted_embeddings(
    cfg: Settings, status: int = 200, vector: Callable[[str], list[float]] = word_vector
) -> tuple[Embeddings, list[dict]]:
    """Embeddings with a key and no network. Any other `status` is how every request fails.

    `vector` turns one text into its vector. By default texts that share words are close.
    """
    requests = []

    def respond(request):
        body = json.loads(request.content)
        requests.append(body)
        if status != 200:
            return httpx.Response(status, json={"error": {"message": "scripted failure"}})
        data = [
            {"object": "embedding", "index": i, "embedding": vector(text)}
            for i, text in enumerate(body["input"])
        ]
        return httpx.Response(200, json={"object": "list", "data": data})

    cfg = cfg.model_copy(update={"embedding_api_key": _TEST_KEY})
    return Embeddings(cfg, transport=httpx.MockTransport(respond)), requests


async def tool_context(client, incident_id: str):
    """What a read tool may see, for one incident of a running test app."""
    deps = client.app.state.services
    case = deps.incidents.get(incident_id)
    snapshot = await deps.integrations.snapshot(case)
    return ToolContext(
        case,
        snapshot,
        deps.knowledge,
        deps.incidents,
        deps.archive,
        deps.topology,
        deps.integrations.list(),
        read_logs,
    )


async def call_tool(context, name: str, **arguments):
    """Runs a registered read tool as the model would, with validated input."""
    tool = registry.tools[name]
    return await tool.run(context, tool.input(**arguments))


@asynccontextmanager
async def device_server(token: str | None):
    """A component's MCP server over streamable HTTP, inside the test. Yields the client and
    the names of the tools that were called. A request without the bearer token gets 401.
    With `token=None` the server needs none, and a request that carries one gets 401.

    Its tools: `read_status` declares that it reads, `restart` that it writes, and
    `read_unannotated` declares nothing.
    """
    called: list[str] = []
    server = FastMCP(
        "device",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def read_status(interface: str = "all") -> dict[str, str]:
        called.append("read_status")
        return {"interface": interface, "oper": "up"}

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
    def restart() -> str:
        called.append("restart")
        return "restarted"

    @server.tool()
    def read_unannotated() -> str:
        called.append("read_unannotated")
        return "uptime 12 days"

    app = server.streamable_http_app()
    expected = f"Bearer {token}".encode() if token is not None else None

    async def guarded(scope, receive, send):
        if scope["type"] == "http" and dict(scope["headers"]).get(b"authorization") != expected:
            await send({"type": "http.response.start", "status": 401, "headers": []})
            await send({"type": "http.response.body", "body": b""})
            return
        await app(scope, receive, send)

    async with server.session_manager.run():
        yield Devices(transport=httpx.ASGITransport(guarded)), called
