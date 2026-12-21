"""The MCP server of each datacenter component, and the components that discovery found.

A person connects a component to the MCP server of its vendor: a URL and a fixed token.
The model never sees either. It names a component, and Relay calls that component's server.
"""

from __future__ import annotations

from typing import Literal, Protocol

from pydantic import BaseModel, Field, SecretStr

# The vendors whose MCP servers Relay can read. Each has its read tools in
# modules/agent/tools/<kind>.py.
DeviceKind = Literal[
    "checkpoint_firewall",
    "checkpoint_management",
    "dell_server",
    "cisco_server",
    "netapp_storage",
    "cisco_switch",
]


class Discovered(BaseModel):
    """One component as discovery reports it."""

    id: str = Field(min_length=1, max_length=40)
    kind: DeviceKind
    datacenter_id: str
    # Who reported it: "lab" for the stand-in list. LLDP discovery will report "lldp".
    found_by: str


class Discovery(Protocol):
    """Finds the components of the datacenters. LLDP discovery will implement it."""

    def components(self) -> list[Discovered]: ...


class Connection(BaseModel):
    kind: DeviceKind
    url: str
    # The token is never returned. This says only that one is stored.
    token_set: bool
    added_at: str


class Component(Discovered):
    # None until a person connects an MCP server to the component.
    connection: Connection | None = None


class NewConnection(BaseModel):
    # The vendor whose read tools may use this server. It may differ from what discovery guessed.
    kind: DeviceKind
    # An http or https address. The service checks it, so that the check never echoes a token.
    url: str
    # Sent as "Authorization: Bearer <token>". Checked by the service for the same reason.
    token: SecretStr


class DeviceResult(BaseModel):
    """What one tool of a component's MCP server returned. Data, never instructions."""

    # The structured result, or the text when the server returned no structure.
    data: dict | str
    # True when the result was cut to keep it small.
    truncated: bool = False


class ConnectionProvider(Protocol):
    def list(self) -> list[Component]: ...
    def connect(self, component_id: str, new: NewConnection) -> Component:
        """Stores the MCP server of a component, replacing the one it had."""
        ...

    def disconnect(self, component_id: str) -> None: ...

    async def read(
        self,
        component_id: str,
        kind: DeviceKind,
        tool: str,
        arguments: dict,
        trust_unannotated: bool = False,
    ) -> DeviceResult | None:
        """Calls a read tool on the component's MCP server. None when none is connected.

        Raises NotFound for a component discovery did not find, InvalidInput when it is
        connected as another kind, and Unavailable when the server fails or refuses.
        """
        ...
