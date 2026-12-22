from app.contracts.integrations import Marks, Sample, Snapshot, Source
from app.core.errors import Unavailable
from app.demo.data import calls, frames

# Do not substitute a switch fault for a missing NetApp recording.
BY_COMPONENT = {"SW": "network", "NA": "storage", "SRV": "server", "CP": "ha", "FW": "ha"}


class RecordedIntegrations:
    """Replays one recorded run per scenario. Needs no network."""

    def list(self):
        return [
            Source(name=vendor, mode="recorded", devices=ds)
            for vendor, ds in [
                ("Cisco Nexus", ["SW-01", "SW-02"]),
                ("NetApp", ["NA-01", "NA-02"]),
                ("Check Point", ["CP-01", "CP-02"]),
                ("Linux", ["SRV-01", "SRV-02"]),
                ("Grafana", []),
            ]
        ]

    def preview(self, incident):
        try:
            return self.replay(incident)
        except Unavailable:
            return Snapshot.empty("recorded")

    async def snapshot(self, incident):
        return self.replay(incident)

    def from_telemetry(self, incident):
        return False

    async def check(self):
        return None

    def replay(self, incident):
        case = incident.scenario
        if case == "unknown":
            # A new incident offline. Replay the run that fits the component in the alert.
            case = BY_COMPONENT.get((incident.component or "").split("-")[0])
        rows = frames.get(case)
        if rows is None:
            raise Unavailable("There is no recording of this incident")
        ha = case == "ha"
        point = rows[1 if ha else 4]
        samples = []
        for row in rows[:4] if ha else rows:
            a, b = row["hosts"].values()
            samples.append(
                Sample(
                    t_s=row["t_s"],
                    observed_at=row["observed_at"],
                    probe_a_ms=a["write_ms"],
                    probe_b_ms=b["write_ms"],
                    volume_ms=row["storage"]["volume_ms"],
                    sw01_crc=row["crc"]["SW-01"][-1],
                    sw02_crc=row["crc"]["SW-02"][-1],
                    cpu_pct=a["cpu_pct"],
                    local_wait_ms=a["local_wait_ms"],
                    **row["ha"],
                )
            )
        return Snapshot(
            telemetry_run_id=point["run_id"],
            samples=samples,
            lldp=point["lldp"],
            interfaces=point["storage"]["interfaces"],
            marks=Marks(baseline_s=0, impact_s=30, recovery_s=90)
            if ha
            else Marks(baseline_s=0, warning_s=90, impact_s=120, recovery_s=210),
            hosts=point["hosts"],
            gateway=point["ha"],
            calls=[c for c in calls if c["result"]["run_id"] == point["run_id"]],
        )
