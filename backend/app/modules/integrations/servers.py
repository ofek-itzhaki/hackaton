from app.contracts.integrations import Reading, Source
from app.core.samples import SERVERS

TOOL = "servers_compare_writes"


class ServersConnector:
    """How long each server waited for a write, and its load at that moment."""

    source = Source(name="Linux", mode="live", devices=SERVERS)

    async def read(self, telemetry, at_s):
        result = await telemetry.call(TOOL, at_s=at_s)
        hosts = {row.component: row.data for row in result.items if row.quality == "ok"}
        a, b = (hosts.get(server, {}) for server in SERVERS)
        sample = {
            "probe_a_ms": a.get("write_ms"),
            "probe_b_ms": b.get("write_ms"),
            "cpu_pct": a.get("cpu_pct"),
            "local_wait_ms": a.get("local_wait_ms"),
        }
        if result.items:
            sample["observed_at"] = result.items[0].observed_at
        return Reading(
            sample=sample,
            hosts=hosts,
            calls=[{"tool": TOOL, "arguments": {"at_s": at_s}, "result": result.model_dump()}],
            missing=[server for server in SERVERS if server not in hosts],
        )
