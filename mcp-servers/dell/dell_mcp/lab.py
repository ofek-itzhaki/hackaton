"""The Dell servers of the lab, as the rack plan and its cabling list describe them.

Source: relay-lab-environment.xlsx, sheets Racks and P2P. Lab data only. Each server has its
own iDRAC, so one process of this MCP server answers for one of them.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Port:
    # As ESXi names it, which is how the cabling list names it.
    name: str
    # As iDRAC names it.
    fqdd: str
    kind: Literal["ethernet", "fibre_channel"]
    path: Literal["a", "b"]
    switch: str
    switch_port: str
    speed_gbps: int
    cable: str


@dataclass(frozen=True)
class Server:
    host_name: str
    rack: str
    rack_unit: int
    address: str
    service_tag: str
    ports: tuple[Port, ...]
    # The port of sw-mgmt that the iDRAC is cabled to.
    idrac_switch_port: str


CPUS = ("CPU.Socket.1", "CPU.Socket.2")
DIMMS = tuple(f"DIMM.Socket.{bank}{slot}" for bank in "AB" for slot in range(1, 5))
DIMM_GIB = 32
PSUS = ("PSU.Slot.1", "PSU.Slot.2")
FANS = tuple(f"Fan.Embedded.{n}" for n in range(1, 7))
# ESXi boots from a mirrored pair of drives.
DRIVES = ("Disk.Bay.0", "Disk.Bay.1")
DRIVE_GIB = 480

UnitType = Literal["fan", "psu", "dimm", "drive"]
UNITS: dict[str, UnitType] = {
    **dict.fromkeys(FANS, "fan"),
    **dict.fromkeys(PSUS, "psu"),
    **dict.fromkeys(DIMMS, "dimm"),
    **dict.fromkeys(DRIVES, "drive"),
}


def _ports(eth: str, fc: str, cables: tuple[str, str, str, str]) -> tuple[Port, ...]:
    """Port 1 of each card goes to SW-01 (path a), port 2 to SW-02 (path b)."""
    return (
        Port("vmnic0", "NIC.Integrated.1-1-1", "ethernet", "a", "SW-01", eth, 25, cables[0]),
        Port("vmnic1", "NIC.Integrated.1-2-1", "ethernet", "b", "SW-02", eth, 25, cables[1]),
        Port("vmhba2", "FC.Slot.2-1", "fibre_channel", "a", "SW-01", fc, 32, cables[2]),
        Port("vmhba3", "FC.Slot.2-2", "fibre_channel", "b", "SW-02", fc, 32, cables[3]),
    )


SERVERS = {
    "dellesx01": Server(
        host_name="dellesx01",
        rack="C01",
        rack_unit=29,
        address="10.10.10.41",
        service_tag="LABESX1",
        ports=_ports("Eth1/21", "fc1/43", ("DAC", "OM4 fiber", "OM4 fiber", "OM4 fiber")),
        idrac_switch_port="Eth1/8",
    ),
    "dellesx02": Server(
        host_name="dellesx02",
        rack="C02",
        rack_unit=29,
        address="10.10.10.42",
        service_tag="LABESX2",
        ports=_ports("Eth1/22", "fc1/44", ("OM4 fiber", "DAC", "OM4 fiber", "OM4 fiber")),
        idrac_switch_port="Eth1/9",
    ),
}
