from app.contracts.integrations import Reading, Source
from app.contracts.telemetry import TelemetryReader
from app.core.samples import GATEWAYS


class GatewayConnector:
    source = Source(name="Check Point", mode="live", devices=GATEWAYS)

    async def read(self, telemetry: TelemetryReader, at_s: int) -> Reading:
        result = await telemetry.call("health_summary", at_s=at_s)
        reading = Reading(
            calls=[
                {
                    "tool": "health_summary",
                    "arguments": {"at_s": at_s},
                    "result": result.model_dump(),
                }
            ]
        )
        for row in result.items:
            if row.source != "checkpoint" or row.kind != "cluster" or row.quality != "ok":
                continue
            if row.component in result.missing or row.t_s != at_s:
                continue
            for member in row.data.get("members", []):
                name = member.get("id")
                if name in GATEWAYS and name not in result.missing and member.get("state"):
                    reading.gateway[name] = member["state"]
            reading.gateway["sync"] = row.data.get("sync")
            reading.sample = {"observed_at": row.observed_at, **reading.gateway}
        reading.missing = [g for g in GATEWAYS if g not in reading.gateway]
        return reading
