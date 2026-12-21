from app.contracts.integrations import Reading, Source
from app.contracts.telemetry import TelemetryReader
from app.core.samples import STORAGE


class StorageConnector:
    source = Source(name="NetApp", mode="live", devices=STORAGE)

    async def read(self, telemetry: TelemetryReader, at_s: int) -> Reading:
        reading = Reading()
        for tool in ("get_volume_performance", "get_lifs"):
            result = await telemetry.call(tool, at_s=at_s)
            reading.calls.append(
                {"tool": tool, "arguments": {"at_s": at_s}, "result": result.model_dump()}
            )
            for row in result.items:
                if (
                    row.source != "netapp"
                    or row.quality != "ok"
                    or row.component in result.missing
                    or row.t_s != at_s
                ):
                    continue
                latency = row.data.get("write_latency_ms")
                if row.kind == "volume" and isinstance(latency, int) and latency >= 0:
                    reading.sample["volume_ms"] = latency
                elif row.kind == "lif" and row.data.get("status") in ("up", "down"):
                    reading.interfaces.append(row.data)
                    reading.sample[f"lif_{row.component}"] = row.data["status"]
                else:
                    continue
                reading.sample["observed_at"] = row.observed_at
            reading.missing.extend(result.missing)
        if not reading.sample:
            reading.missing.extend(STORAGE)
        return reading
