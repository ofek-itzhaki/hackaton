"""Live measurements from the Prometheus data source of a datacenter's Grafana.

The lab simulator exports its state as relay_* metrics with the labels `run_id` and `component`.
Devices → Monitoring names the Grafana and the UID of that data source. The last minutes are
read through Grafana's data source proxy and become the same Snapshot the telemetry service
gives.

The lab names its servers and storage differently from Relay. A server is recognised by the
service path its write probe measures, and the storage systems by their order.
"""

import time
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

from app.contracts.connections import ConnectionProvider, MonitoringServer
from app.contracts.incidents import Incident
from app.contracts.integrations import Sample, Snapshot
from app.core.errors import Unavailable
from app.core.grafana import GrafanaClients
from app.core.samples import GATEWAYS, SERVERS, STORAGE, SWITCHES

from .live import EVERY_S, SAMPLES, UNKNOWN, find_marks

JOB = "relay-simulations"
# The write probe of each service path, and the server Relay shows for it.
PATHS = {"files-a": ("probe_a_ms", SERVERS[0]), "files-b": ("probe_b_ms", SERVERS[1])}
# How far back the first metric of a run is searched, to count the seconds of the run.
RUN_LOOKBACK_S = 86400
# How long after the incident opened the samples end. The alert fires after the fault began.
AFTER_OPENING_S = 150

Series = list[tuple[dict[str, str], dict[int, float]]]


class MetricSource:
    def __init__(
        self,
        connections: ConnectionProvider,
        clients: Callable[[], GrafanaClients],
        now: Callable[[], float] = time.time,
    ):
        self.connections = connections
        self.clients = clients
        self.now = now

    def server(self, incident: Incident | None) -> MonitoringServer | None:
        """The Grafana whose metrics measure this incident, or None."""
        if incident is None:
            return None
        return next(
            (
                s
                for s in self.connections.monitoring()
                if s.datacenter_id == incident.datacenter_id and s.prometheus_uid
            ),
            None,
        )

    async def check(self) -> str | None:
        """What the first metrics source answers now. None when no datacenter names one."""
        server = next((s for s in self.connections.monitoring() if s.prometheus_uid), None)
        if server is None:
            return None
        clients = self.clients()
        try:
            run_id, _ = await self._run(_Reader(clients, server), int(self.now()))
        finally:
            await clients.close()
        return f"Grafana metrics of {server.datacenter_id}, run {run_id}"

    async def snapshot(self, incident: Incident) -> Snapshot:
        server = self.server(incident)
        if server is None:
            raise Unavailable("No Grafana metrics are set for this datacenter")
        clients = self.clients()
        try:
            return await self._read(_Reader(clients, server), incident)
        finally:
            await clients.close()

    async def _run(self, reader: "_Reader", at: int) -> tuple[str, int]:
        """The run that was measured at `at`, and when its first metric appeared.

        A run that ended stays visible for some minutes after the next one began, so the run
        that began last is the one that was running.
        """
        active = await reader.instant(f'relay_run_active{{job="{JOB}"}} == 1', at)
        seen = await reader.range(
            f'count by (run_id) (relay_run_active{{job="{JOB}"}})', at - RUN_LOOKBACK_S, at, 60
        )
        began = {labels.get("run_id"): min(values) for labels, values in seen if values}
        runs = [labels.get("run_id") for labels, _ in active if labels.get("run_id") in began]
        if not runs:
            raise Unavailable("No simulation run was active in the Grafana metrics")
        run_id = max(runs, key=lambda run: began[run])
        return run_id, began[run_id]

    async def _read(self, reader: "_Reader", incident: Incident) -> Snapshot:
        # The fault is read at its own time: the samples end shortly after the incident opened.
        opened_at = datetime.fromisoformat(incident.opened_at)
        opened = int((opened_at if opened_at.tzinfo else opened_at.replace(tzinfo=UTC)).timestamp())
        now = min(int(self.now()), opened + AFTER_OPENING_S)
        run_id, started = await self._run(reader, now)
        scope = f'job="{JOB}",run_id="{run_id}"'
        # The newest sample is this very moment: an alert arrives seconds after its fault, and
        # waiting for the next round time would leave the fault out.
        last = now
        first = last - EVERY_S * min(SAMPLES - 1, max(0, (last - started) // EVERY_S))

        async def read(metric: str, where: str = "", worst: str = "") -> Series:
            query = f"{metric}{{{scope}{where}}}"
            if worst:
                # A slow write or a port that drops can be shorter than the time between two
                # samples, so each sample holds the worst value since the one before it.
                query = f"{worst}_over_time({query}[{EVERY_S}s])"
            return await reader.range(query, first, last, EVERY_S)

        writes = await read("relay_write_ms", worst="max")
        cpu = await read("relay_cpu_percent", ',device_type="server"')
        crc = await read("relay_crc_errors", ',device_type="switch"')
        ports = await read("relay_port_up", ',device_type="switch"', worst="min")
        up = await read("relay_device_up", worst="min")
        sync = await read("relay_sync_up", worst="min")

        clock = await self._clock(reader, run_id, first, last, started)

        # The lab's name of each server and storage system, as Relay names it.
        names = {}
        for labels, _ in writes:
            if labels.get("service_path") in PATHS:
                names[labels.get("component")] = PATHS[labels["service_path"]][1]
        arrays = sorted({m["component"] for m, _ in up if m.get("device_type") == "netapp"})
        names |= dict(zip(arrays, STORAGE, strict=False))
        load = {names[m["component"]]: v for m, v in cpu if m.get("component") in names}
        facing = [(m, v) for m, v in ports if names.get(m.get("peer")) in STORAGE]

        moments: dict[int, dict] = {}
        for at in range(first, last + 1, EVERY_S):
            values: dict = {}
            for labels, series in writes:
                if labels.get("service_path") in PATHS and at in series:
                    values[PATHS[labels["service_path"]][0]] = round(series[at])
            if at in load.get(SERVERS[0], {}):
                values["cpu_pct"] = round(load[SERVERS[0]][at])
            for switch in SWITCHES:
                name = switch.lower().replace("-", "")
                errors = [v[at] for m, v in crc if m.get("component") == switch and at in v]
                if errors:
                    values[f"{name}_crc"] = round(sum(errors))
                links = [v[at] for m, v in facing if m.get("component") == switch and at in v]
                if links:
                    values[f"{name}_port"] = "up" if all(links) else "down"
            for labels, series in up:
                if labels.get("component") in GATEWAYS and at in series:
                    values[labels["component"]] = "up" if series[at] else "down"
            states = [v[at] for _, v in sync if at in v]
            if states:
                values["sync"] = "in_sync" if all(states) else "out_of_sync"
            if values:
                moments[at] = values
        if not moments:
            raise Unavailable("Grafana returned no measurement of this run")

        samples = [
            Sample(
                t_s=clock(at),
                observed_at=datetime.fromtimestamp(at, UTC).isoformat().replace("+00:00", "Z"),
                **{**UNKNOWN, **values},
            )
            for at, values in moments.items()
        ]
        marks = find_marks(samples)
        at_s = samples[-1].t_s if marks.impact_s is None else marks.impact_s
        at = next(at for at in moments if clock(at) == at_s)
        point = moments[at]
        hosts = {}
        for field, server in PATHS.values():
            if point.get(field) is not None:
                hosts[server] = {"write_ms": point[field]}
                if at in load.get(server, {}):
                    hosts[server]["cpu_pct"] = round(load[server][at])
        counters = {(m.get("component"), m.get("port")): v for m, v in crc}
        links = []
        for m, v in facing:
            if m.get("component") not in SWITCHES or m.get("purpose") != "Data" or at not in v:
                continue
            counter = counters.get((m["component"], m.get("port")), {})
            now_total, then = counter.get(at), counter.get(at - EVERY_S)
            # A total that went down means that the counter was reset.
            known = now_total is not None and then is not None and now_total >= then
            links.append(
                {
                    "local": m["component"],
                    "port": m.get("port"),
                    "neighbor": names[m["peer"]],
                    "remote_port": m.get("peer_port"),
                    "oper": "up" if v[at] else "down",
                    "crc_delta": round(now_total - then) if known else None,
                }
            )
        # The map shows the first link of a switch: one that is down, then one with new errors.
        links.sort(key=lambda link: (link["oper"] == "up", not link["crc_delta"]))
        measured = set(hosts) | {g for g in GATEWAYS if g in point}
        measured |= {s for s in SWITCHES if f"{s.lower().replace('-', '')}_crc" in point}
        return Snapshot(
            mode="live",
            telemetry_run_id=run_id,
            samples=samples,
            marks=marks,
            lldp=links,
            interfaces=[],
            hosts=hosts,
            gateway={k: point[k] for k in (*GATEWAYS, "sync") if k in point},
            # The storage systems export no latency, so they stay not measured.
            missing=sorted(set(GATEWAYS + SWITCHES + SERVERS + STORAGE) - measured),
        )

    async def _clock(
        self, reader: "_Reader", run_id: str, first: int, last: int, started: int
    ) -> Callable[[int], int]:
        """The second of the simulation run at a moment. Device tools are asked for that second.

        The simulator writes its own clock in every log line, and it can run faster than real
        time. Without the logs, the seconds since the first metric of the run are the best guess.
        """
        ticks = await reader.clock(run_id, first, last) if reader.logs else {}
        if not ticks:
            return lambda at: at - started
        known = sorted(ticks)
        span = known[-1] - known[0]
        speed = (ticks[known[-1]] - ticks[known[0]]) / span if span else 1

        def read(at: int) -> int:
            near = min(known, key=lambda k: abs(k - at))
            return round(ticks[near] + (at - near) * speed)

        return read


class _Reader:
    """Queries one Prometheus data source through Grafana. Errors never quote the answer."""

    def __init__(self, clients: GrafanaClients, server: MonitoringServer):
        self.clients = clients
        self.url = server.url.rstrip("/")
        self.path = f"/api/datasources/proxy/uid/{server.prometheus_uid}/api/v1/"
        self.logs = server.loki_uid and f"/api/datasources/proxy/uid/{server.loki_uid}/loki/api/v1/"

    async def instant(self, query: str, at: float) -> Series:
        rows = await self._get(self.path + "query", {"query": query, "time": at})
        return [(row["metric"], {int(row["value"][0]): float(row["value"][1])}) for row in rows]

    async def range(self, query: str, start: int, end: int, step: int) -> Series:
        params = {"query": query, "start": start, "end": end, "step": step}
        rows = await self._get(self.path + "query_range", params)
        return [(row["metric"], {int(t): float(v) for t, v in row["values"]}) for row in rows]

    async def clock(self, run_id: str, start: int, end: int) -> dict[int, float]:
        """The newest simulation second the log lines of the run name, at each sample time."""
        lines = f'{{service_name="{JOB}"}} | json | run_id="{run_id}" | unwrap t_s'
        query = f"max(max_over_time({lines} [{EVERY_S}s]))"
        params = {"query": query, "start": start, "end": end, "step": EVERY_S}
        rows = await self._get(self.logs + "query_range", params)
        return {int(t): float(v) for row in rows for t, v in row["values"]}

    async def _get(self, path: str, params: dict) -> list[dict]:
        try:
            response = await self.clients.get(self.url).get(path, params=params)
            response.raise_for_status()
            body = response.json()
            if body["status"] != "success":
                raise ValueError(body["status"])
            return body["data"]["result"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise Unavailable("Grafana did not answer the metrics query") from exc
