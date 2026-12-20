"""Replace this factory in the topology workstream. See app/contracts/topology.py."""

from app.contracts.topology import TopologyProvider
from app.core.config import Settings


def build(*, settings: Settings) -> TopologyProvider:
    raise RuntimeError(
        "topology real provider not implemented. Use mock mode or implement app/modules/topology/service.py"
    )
