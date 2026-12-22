"""A simulated optical reading. No connector reads the transceivers, so only the demo has one."""

from app.contracts.agent import AgentProvider, Answer, Evidence, NextCheck
from app.contracts.integrations import Snapshot
from app.modules.agent.next_check import OPTICAL_LINK, OPTICS

MOCK_OPTICS = {
    "simulated": True,
    "link": OPTICAL_LINK,
    "rx_dbm": {"SW-01": -9.8, "NA-01": -2.6},
}


class SimulatedOptics:
    """An agent whose optics check answers for a recorded incident. The rest is unchanged."""

    def __init__(self, agent: AgentProvider) -> None:
        self.agent = agent

    def __getattr__(self, name: str) -> object:
        return getattr(self.agent, name)

    async def run_next_check(self, check: NextCheck, snapshot: Snapshot) -> Answer:
        answer = await self.agent.run_next_check(check, snapshot)
        # A live incident never shows the simulated reading.
        return reading() if check.id == OPTICS.id and snapshot.mode == "recorded" else answer


def reading() -> Answer:
    rx = MOCK_OPTICS["rx_dbm"]
    gap = round(rx["NA-01"] - rx["SW-01"], 1)
    return Answer(
        ans=f"Simulated reading: SW-01 receives {rx['SW-01']} dBm and NA-01 {rx['NA-01']} dBm. "
        f"The signal into SW-01 is {gap} dB weaker. Ask the site team to inspect that end. "
        "The cause is still unconfirmed.",
        sources=[Evidence(title="optical_readings", result=MOCK_OPTICS)],
    )
