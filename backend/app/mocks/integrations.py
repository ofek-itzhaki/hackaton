from app.contracts.integrations import Sample, Snapshot, Source

from .fixtures import calls, frames


class MockIntegrations:
    def list(self):
        return [
            Source(name=vendor, mode="mock", devices=ds)
            for vendor, ds in [
                ("Cisco Nexus", ["SW-01", "SW-02"]),
                ("NetApp", ["NA-01", "NA-02"]),
                ("Check Point", ["CP-01", "CP-02"]),
                ("Linux", ["SRV-01", "SRV-02"]),
                ("Grafana", []),
            ]
        ]

    def snapshot(self, incident):
        rows = frames[incident.scenario]
        ha = incident.scenario == "ha"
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
            run_id=point["run_id"],
            samples=samples,
            lldp=point["lldp"],
            interfaces=point["storage"]["interfaces"],
            hosts=point["hosts"],
            gateway=point["ha"],
            calls=[c for c in calls if c["expected"]["run_id"] == point["run_id"]],
        )
