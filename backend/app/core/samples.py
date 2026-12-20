"""What the stored samples say. Shared by the connectors, the map and the rules agent."""

from app.contracts.integrations import Sample, Snapshot

# A healthy write takes about 5 ms. Grafana alerts at 200 ms.
SLOW_WRITE_MS = 50
GATEWAYS = ["CP-01", "CP-02"]
SWITCHES = ["SW-01", "SW-02"]
SERVERS = ["SRV-01", "SRV-02"]
STORAGE = ["NA-01", "NA-02"]


def slow(write_ms: int | None) -> bool:
    return write_ms is not None and write_ms > SLOW_WRITE_MS


def incident_sample(snapshot: Snapshot) -> Sample | None:
    """The moment of the fault, or the newest sample when no fault was found."""
    at_s = snapshot.marks.impact_s
    found = next((s for s in snapshot.samples if s.t_s == at_s), None)
    return found or (snapshot.samples[-1] if snapshot.samples else None)


def crc_total(sample: Sample, switch: str) -> int | None:
    return sample.sw01_crc if switch == "SW-01" else sample.sw02_crc


def before(samples: list[Sample], sample: Sample) -> Sample | None:
    return max((s for s in samples if s.t_s < sample.t_s), key=lambda s: s.t_s, default=None)


def new_errors(samples: list[Sample], sample: Sample, switch: str) -> int | None:
    """CRC errors since the sample before this one. None when that cannot be known."""
    previous = before(samples, sample)
    now, then = crc_total(sample, switch), previous and crc_total(previous, switch)
    # A total that went down means that the counter was reset.
    return None if now is None or then is None or now < then else now - then
