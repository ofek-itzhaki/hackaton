"""The read tools the model may choose, besides telemetry. One file per source.

    class Input(BaseModel):
        query: str = Field(description="Words to look for, in Hebrew or English")

    class Output(BaseModel):
        passages: list[Passage]

    @tool(name="search_documents", station=4, input=Input)
    async def search_documents(context: ToolContext, input: Input) -> Output:
        '''Finds passages in the runbook and the documents of this incident. Use it before
        recommending an action, to cite the procedure.'''
        ...

A file registers its tools when it is imported. Add its name to TOOL_FILES at the bottom.
How to write one: .claude/skills/add-agent-tool/SKILL.md
"""

import dataclasses
import importlib
import inspect
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from anthropic.lib.tools import BetaAsyncFunctionTool
from pydantic import BaseModel

from app.contracts.connections import ConnectionProvider
from app.contracts.incidents import Incident, IncidentProvider
from app.contracts.integrations import LogEntry, Snapshot, Source
from app.contracts.knowledge import KnowledgeProvider
from app.contracts.topology import TopologyProvider
from app.core.archive import Archive
from app.core.llm import read_tool

# The five stations of an investigation, in the order the map visits them.
STATIONS = ("impact", "gateways", "network", "storage", "decision")


@dataclass
class ToolContext:
    """What a tool may read. Built once per investigation. A tool never keeps state itself."""

    incident: Incident
    snapshot: Snapshot
    knowledge: KnowledgeProvider
    incidents: IncidentProvider
    archive: Archive
    topology: TopologyProvider | None = None
    # The connected measurement sources, as the sources panel lists them.
    sources: list[Source] = dataclasses.field(default_factory=list)
    # Turns stored samples into the lines of the log panel. In modules/integrations/logs.py.
    logs: Callable[[Incident, Snapshot], list[LogEntry]] | None = None
    # The MCP servers of the components. None when the investigation may not read them.
    connections: ConnectionProvider | None = None


@dataclass(frozen=True)
class Tool:
    name: str
    # What it returns and when to use it. The model chooses by this text alone.
    description: str
    # The station whose progress it shows on the map, 0 to 4.
    station: int
    input: type[BaseModel]
    run: Callable[[ToolContext, BaseModel], Awaitable[BaseModel]]


class Registry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}

    def tool(self, *, name: str, station: int, input: type[BaseModel]):
        """Registers the function below it. Its docstring is what the model reads."""

        def register(run):
            description = " ".join((inspect.getdoc(run) or "").split())
            problem = self._problem(name, description, station, input, run)
            if problem:
                raise ValueError(f"Tool {name}: {problem}")
            self.tools[name] = Tool(name, description, station, input, run)
            return run

        return register

    def _problem(self, name, description, station, input, run) -> str | None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{2,63}", name):
            return "the name is lowercase words joined by _"
        if name in self.tools:
            return "the name is already registered"
        if station not in range(len(STATIONS)):
            return "the station is 0 to 4"
        if len(description) < 60:
            return "the docstring says what it returns and when to use it, in 60 characters or more"
        if not inspect.iscoroutinefunction(run):
            return "the function is async"
        if not (isinstance(input, type) and issubclass(input, BaseModel)):
            return "the input is a pydantic model"
        for field, info in input.model_fields.items():
            if not info.description:
                return f"the input field {field} has no description"
        return None

    def station(self, name: str) -> int | None:
        found = self.tools.get(name)
        return found.station if found else None

    def build(
        self,
        context: ToolContext,
        on_result: Callable[[str, dict, BaseModel | Exception], None] | None = None,
        allow: set[str] | None = None,
    ) -> list[BetaAsyncFunctionTool]:
        """Model tools for one investigation. `allow` limits them by name."""
        if allow is not None and (unknown := sorted(allow - set(self.tools))):
            raise ValueError(f"Not registered: {', '.join(unknown)}")

        def bind(tool: Tool):
            async def call(input: BaseModel) -> BaseModel:
                result = await tool.run(context, input)
                if not isinstance(result, BaseModel):
                    raise TypeError(f"Tool {tool.name} must return a pydantic model")
                return result

            return read_tool(tool.name, tool.description, tool.input, call, on_result)

        names = sorted(self.tools if allow is None else allow)
        return [bind(self.tools[name]) for name in names]


registry = Registry()
tool = registry.tool

# The tool files, imported after the registry exists so that they register.
# The vendor files list the read functions of each vendor's MCP server. See devices.py.
TOOL_FILES = (
    "grafana",
    "alerts",
    "documents",
    "history",
    "mapping",
    "measurements",
    "reports",
    "checkpoint_firewall",
    "checkpoint_management",
    "cisco_server",
    "cisco_switch",
    "dell_server",
    "linux_server",
    "netapp_storage",
)
for _file in TOOL_FILES:
    importlib.import_module(f"{__name__}.{_file}")
