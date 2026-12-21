"""Read tools for Check Point management servers, through the MCP server connected to each management server.

To add a function, copy the template below, give it a name that says what it reads, set
`mcp_tool` to the tool's name on the MCP server and describe it for the model. The rules are
in devices.py. Then add the name to the investigator's allow set and to docs/architecture.md.
"""

from app.modules.agent.tools.devices import Vendor

management = Vendor(kind="checkpoint_management", station=1)

# The read functions of the MCP server. None is listed yet. The template needs
# `from pydantic import Field` and `DeviceInput` from devices.py.
#
# class ExampleInput(DeviceInput):
#     argument: str = Field(description="What it is, with an example value", max_length=80)
#
# management.function(
#     name="<what_it_reads>",
#     mcp_tool="<the tool's name on the MCP server>",
#     input=ExampleInput,
#     description="Returns ... Use it when ... It does not tell ...",
# )
