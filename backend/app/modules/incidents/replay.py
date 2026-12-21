"""Whether the screen may replay an investigation from its stored measurements."""

from app.contracts.incidents import Scenario
from app.contracts.integrations import Snapshot

# The moments each replay shows. A gateway failover has no warning before it, so ha needs none.
MOMENTS: dict[Scenario, tuple[str, ...]] = {
    "network": ("baseline_s", "warning_s", "impact_s", "recovery_s"),
    "server": ("baseline_s", "warning_s", "impact_s", "recovery_s"),
    "ha": ("baseline_s", "impact_s", "recovery_s"),
}


def replayable(scenario: Scenario, snapshot: Snapshot) -> bool:
    """A known fault, nothing missing, and a sample at every moment its replay shows."""
    moments = MOMENTS.get(scenario)
    if moments is None or snapshot.missing:
        return False
    measured = {sample.t_s for sample in snapshot.samples}
    return all(getattr(snapshot.marks, moment) in measured for moment in moments)
