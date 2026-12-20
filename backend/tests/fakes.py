"""Stand-ins that exercise the real clients: recorded telemetry and a scripted model.

`recorded_telemetry("network")` answers the calls listed in scripts/telemetry.py.
`scripted_llm(cfg, turns)` returns an LLM that replays `turns`, and the requests it received.
"""

import json
from contextlib import asynccontextmanager
from pathlib import Path

import httpx2
from mcp.server.lowlevel import Server
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.types import CallToolResult, TextContent, Tool

from app.core.config import Settings
from app.core.llm import LLM
from app.core.telemetry import Telemetry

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
