"""Where the list of components comes from.

LLDP discovery is not written. Until it is, `LabDiscovery` returns the lab components in
app/data/discovered.json. A real discovery implements `Discovery` from contracts/connections.py
and is passed to `build()` in service.py instead.
"""

from pydantic import TypeAdapter

from app.contracts.connections import Discovered
from app.data import folder


class LabDiscovery:
    def components(self) -> list[Discovered]:
        return TypeAdapter(list[Discovered]).validate_json(
            (folder / "discovered.json").read_bytes()
        )
