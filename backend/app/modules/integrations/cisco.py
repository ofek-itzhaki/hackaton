from app.contracts.integrations import Reading, Source
from app.core.samples import SWITCHES

PORT = "get_nd_fabric_network_analytics"
NEIGHBORS = "get_nd_unified_topology"


class CiscoConnector:
    """The port that leads to the storage on each switch, and who is connected to it."""

    source = Source(name="Cisco Nexus", mode="live", devices=SWITCHES)

    async def read(self, telemetry, at_s):
        reading = Reading()
        for switch in SWITCHES:
            arguments = {"switch_id": switch, "at_s": at_s}
            result = await telemetry.call(PORT, **arguments)
            reading.calls.append(
                {"tool": PORT, "arguments": arguments, "result": result.model_dump()}
            )
            row = next((r for r in result.items if r.kind == "port" and r.quality == "ok"), None)
            if row is None:
                reading.missing.append(switch)
                continue
            name = switch.lower().replace("-", "")
            reading.sample["observed_at"] = row.observed_at
            reading.sample[f"{name}_crc"] = row.data.get("crc_total")
            reading.sample[f"{name}_port"] = row.data.get("oper")
        # No neighbor yet is normal in the first 90 seconds. It does not mean a cable is out.
        links = await telemetry.call(NEIGHBORS, at_s=at_s)
        reading.lldp = [row.data for row in links.items if row.quality == "ok"]
        return reading
