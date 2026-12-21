import logging

from app.contracts.integrations import Marks, Reading, Sample, Snapshot
from app.core.errors import Unavailable
from app.core.samples import GATEWAYS, SERVERS, STORAGE, SWITCHES, before, new_errors, slow
from app.core.telemetry import TelemetryError, TelemetryReset

from .checkpoint import GatewayConnector
from .cisco import CiscoConnector
from .netapp import StorageConnector
from .servers import ServersConnector

# Add the next vendor here. Until then its devices are listed as missing.
CONNECTORS = [ServersConnector(), CiscoConnector()]
EVERY_S = 30  # The write probe runs at this rate, so no slow write is skipped.
SAMPLES = 16
UNKNOWN = dict.fromkeys(Sample.model_fields.keys() - {"t_s", "observed_at"})


class LiveIntegrations:
    """Reads the last minutes from the telemetry service and finds the fault in them."""

    def __init__(self, telemetry, connectors=CONNECTORS, metrics=None):
        self.telemetry = telemetry
        self.connectors = connectors
        # Reads a datacenter whose monitoring settings name a metrics data source.
        self.metrics = metrics

    def list(self):
        return [c.source for c in self.connectors]

    def preview(self, incident):
        # Opening a page must not read telemetry. The investigation does.
        return Snapshot.empty("live")

    def from_telemetry(self, incident):
        return not (self.metrics and self.metrics.server(incident))

    async def check(self):
        return await self.metrics.check() if self.metrics else None

    async def snapshot(self, incident):
        if not self.from_telemetry(incident):
            return await self.metrics.snapshot(incident)
        connectors = list(self.connectors)
        component = (incident.component or "").upper() if incident else ""
        if component.startswith(("NA-", "NETAPP")):
            connectors.append(StorageConnector())
        elif component.startswith(("CP-", "FW-", "FIREWALL")):
            connectors.append(GatewayConnector())
        async with self.telemetry.session() as reader:
            now = (await reader.call("servers_compare_writes")).as_of_s
            last = now // EVERY_S * EVERY_S
            first = max(0, last - EVERY_S * (SAMPLES - 1))
            moments = {}
            for at_s in range(first, last + 1, EVERY_S):
                moments[at_s] = [await self.read(c, reader, at_s) for c in connectors]
            run_id = reader.run_id
        samples = []
        for at_s, readings in moments.items():
            values = {k: v for r in readings for k, v in r.sample.items()}
            if "observed_at" in values:
                samples.append(Sample(t_s=at_s, **{**UNKNOWN, **values}))
        if not samples:
            raise Unavailable("No system returned a measurement")
        marks = find_marks(samples)
        at_s = samples[-1].t_s if marks.impact_s is None else marks.impact_s
        chosen = moments[at_s]
        connected = {device for c in connectors for device in c.source.devices}
        waiting = set(GATEWAYS + SWITCHES + SERVERS + STORAGE) - connected
        return Snapshot(
            mode="live",
            telemetry_run_id=run_id,
            samples=samples,
            marks=marks,
            lldp=[x for r in chosen for x in r.lldp],
            interfaces=[x for r in chosen for x in r.interfaces],
            hosts={k: v for r in chosen for k, v in r.hosts.items()},
            gateway={k: v for r in chosen for k, v in r.gateway.items()},
            calls=[x for r in chosen for x in r.calls],
            missing=sorted(waiting.union(*(r.missing for r in chosen))),
        )

    async def read(self, connector, reader, at_s) -> Reading:
        try:
            return await connector.read(reader, at_s)
        except TelemetryReset:
            raise
        except TelemetryError as exc:
            logging.warning("%s at +%s s: %s", connector.source.name, at_s, exc)
            return Reading(missing=connector.source.devices)


def find_marks(samples: list[Sample]) -> Marks:
    """The slowest write, or the first device that went down, and the samples around it."""

    def write(s):
        return max(s.probe_a_ms or 0, s.probe_b_ms or 0)

    def down(s):
        return "down" in s.model_dump().values()

    def errors(s):
        return any((new_errors(samples, s, switch) or 0) > 0 for switch in SWITCHES)

    def healthy(s):
        measured = s.probe_a_ms is not None and s.probe_b_ms is not None
        return measured and not (slow(write(s)) or slow(s.volume_ms) or down(s) or errors(s))

    worst = max(samples, key=write)
    impact = (
        worst
        if slow(write(worst))
        else next((s for s in samples if down(s) or slow(s.volume_ms)), None)
    )
    baseline = samples[0] if healthy(samples[0]) else None
    if impact is None:
        return Marks(baseline_s=baseline and baseline.t_s)
    previous = before(samples, impact)
    warned = previous and (errors(previous) or (previous.cpu_pct or 0) >= 80)
    after = [s for s in samples if s.t_s > impact.t_s]
    # One good sample is not a recovery.
    threes = (after[i : i + 3] for i in range(len(after) - 2))
    back = next((three[-1] for three in threes if all(map(healthy, three))), None)
    return Marks(
        baseline_s=baseline and baseline.t_s,
        warning_s=previous.t_s if warned else None,
        impact_s=impact.t_s,
        recovery_s=back and back.t_s,
    )
