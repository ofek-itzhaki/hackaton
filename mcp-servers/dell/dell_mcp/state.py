"""The state of one server over time, built from the faults a person started at the console.

Nothing is stored per sample. The state at any moment is computed from the list of faults, so a
read at the time of an alert sees what was true then, and the log follows from the same list.
"""

import math
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from .lab import UNITS, Port, Server

FaultKind = Literal["failed", "down", "flapping", "cpu_high", "off"]
# A flapping port is down for this long, then up for as long, and again.
FLAP_HALF_PERIOD_S = 10
CPU_THRESHOLD_PCT = 90


@dataclass
class Fault:
    # A unit such as PSU.Slot.1, a port such as vmnic0, "cpu" or "power".
    target: str
    kind: FaultKind
    start_s: float
    end_s: float | None = None
    # The CPU usage of a cpu_high fault.
    value: float | None = None

    def active(self, t_s: float) -> bool:
        return self.start_s <= t_s and (self.end_s is None or t_s < self.end_s)


@dataclass(frozen=True)
class Event:
    """One line of the iDRAC Lifecycle Log. The message IDs imitate iDRAC's, they are not its
    full catalog."""

    t_s: float
    message_id: str
    severity: Literal["OK", "Warning", "Critical"]
    message: str
    # For the log record: what changed and how.
    target: str
    state: str
    previous: str
    category: Literal["hardware", "link", "cpu", "power"]


def iso(when: datetime) -> str:
    return when.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Machine:
    def __init__(
        self,
        server: Server,
        component: str | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ):
        self.server = server
        # The ID Relay and Grafana know the server by, such as SRV-01.
        self.component = component or server.host_name
        self.clock = clock
        self.started = clock()
        # A new run each time the process starts. Its earlier records are gone.
        self.run_id = secrets.token_hex(8)
        self.faults: list[Fault] = []

    # Time

    def now_s(self) -> float:
        return (self.clock() - self.started).total_seconds()

    def time_of(self, t_s: float) -> str:
        return iso(self.started + timedelta(seconds=t_s))

    def moment(self, at: str | None) -> float:
        """Seconds since the start for an ISO time, or now. Raises ValueError with a reason
        that may be shown."""
        if at is None:
            return self.now_s()
        try:
            when = datetime.fromisoformat(at)
        except ValueError:
            raise ValueError(
                "at must be an ISO 8601 time with a zone, such as 2026-12-21T08:01:00Z"
            ) from None
        if when.tzinfo is None:
            raise ValueError("at needs a time zone, such as 2026-12-21T08:01:00Z")
        t_s = (when - self.started).total_seconds()
        if t_s < 0:
            raise ValueError(
                f"Nothing was recorded before {iso(self.started)}, when the record began"
            )
        if t_s > self.now_s() + 1:
            raise ValueError("at is in the future")
        return t_s

    # Changes, from the console

    def start(self, target: str, kind: FaultKind, value: float | None = None) -> None:
        self.clear(target)
        self.faults.append(Fault(target, kind, self.now_s(), value=value))

    def clear(self, target: str | None = None) -> int:
        """Ends the active faults of one target, or all. Returns how many ended."""
        now = self.now_s()
        ended = [f for f in self.faults if f.end_s is None and target in (None, f.target)]
        for fault in ended:
            fault.end_s = now
        return len(ended)

    def active(self, t_s: float) -> list[Fault]:
        return [f for f in self.faults if f.active(t_s)]

    # The state at a moment

    def fault_of(self, target: str, t_s: float) -> Fault | None:
        return next((f for f in self.active(t_s) if f.target == target), None)

    def powered(self, t_s: float) -> bool:
        return self.fault_of("power", t_s) is None

    def unit_ok(self, unit: str, t_s: float) -> bool:
        return self.fault_of(unit, t_s) is None

    def link_up(self, port: Port, t_s: float) -> bool:
        if not self.powered(t_s):
            return False
        fault = self.fault_of(port.name, t_s)
        if fault is None:
            return True
        if fault.kind == "flapping":
            return int((t_s - fault.start_s) // FLAP_HALF_PERIOD_S) % 2 == 1
        return False

    def cpu_usage(self, t_s: float) -> float | None:
        """None while the server is off: nothing runs, so nothing was measured."""
        if not self.powered(t_s):
            return None
        fault = self.fault_of("cpu", t_s)
        if fault is not None and fault.value is not None:
            return fault.value
        return round(22 + 6 * math.sin(t_s / 90), 1)

    def link_changes(self, port: Port, since_s: float, t_s: float) -> int:
        return sum(
            1 for e in self.events(since_s, t_s) if e.target == port.name and e.category == "link"
        )

    # The log

    def events(self, since_s: float, until_s: float) -> list[Event]:
        """Every event in (since_s, until_s], oldest first."""
        found = [e for f in self.faults for e in self._events_of(f, until_s)]
        return sorted((e for e in found if since_s < e.t_s <= until_s), key=lambda e: e.t_s)

    def _events_of(self, fault: Fault, until_s: float) -> list[Event]:
        end = fault.end_s
        if fault.kind == "flapping":
            port = self._port(fault.target)
            ended = end is not None and end <= until_s
            if ended:
                # The flips strictly before the end. At the end the fault is over.
                flips = math.ceil((end - fault.start_s) / FLAP_HALF_PERIOD_S)
            else:
                flips = int((until_s - fault.start_s) // FLAP_HALF_PERIOD_S) + 1
            found = [
                self._link_event(port, fault.start_s + i * FLAP_HALF_PERIOD_S, up=i % 2 == 1)
                for i in range(max(flips, 0))
            ]
            # Ending while down brings the link back.
            if ended and flips % 2 == 1:
                found.append(self._link_event(port, end, up=True))
            return found
        if fault.kind == "cpu_high" and (fault.value or 0) <= CPU_THRESHOLD_PCT:
            # A set usage under the threshold is not an event.
            return []
        found = [self._change(fault, fault.start_s, began=True)]
        if end is not None:
            found.append(self._change(fault, end, began=False))
        return found

    def _port(self, name: str) -> Port:
        return next(p for p in self.server.ports if p.name == name)

    def _link_event(self, port: Port, t_s: float, up: bool) -> Event:
        prefix = "NIC" if port.kind == "ethernet" else "FC"
        if up:
            return Event(
                t_s,
                f"{prefix}101",
                "OK",
                f"The {port.fqdd} network link is started.",
                port.name,
                "up",
                "down",
                "link",
            )
        return Event(
            t_s,
            f"{prefix}100",
            "Warning",
            f"The {port.fqdd} network link is down.",
            port.name,
            "down",
            "up",
            "link",
        )

    def _change(self, fault: Fault, t_s: float, began: bool) -> Event:
        if fault.kind == "down":
            return self._link_event(self._port(fault.target), t_s, up=not began)
        if fault.kind == "off":
            if began:
                return Event(
                    t_s,
                    "SYS1001",
                    "Critical",
                    "The server is powered off.",
                    "power",
                    "off",
                    "on",
                    "power",
                )
            return Event(
                t_s, "SYS1000", "OK", "The server is powered on.", "power", "on", "off", "power"
            )
        if fault.kind == "cpu_high":
            if began:
                text = f"CPU usage is {fault.value:g}%, above the {CPU_THRESHOLD_PCT}% threshold."
                return Event(t_s, "CPU9001", "Warning", text, "cpu", "high", "normal", "cpu")
            text = f"CPU usage is back below the {CPU_THRESHOLD_PCT}% threshold."
            return Event(t_s, "CPU9000", "OK", text, "cpu", "normal", "high", "cpu")
        unit = fault.target
        bad, good = HARDWARE_MESSAGES[UNITS[unit]]
        if began:
            message_id, text = bad
            return Event(
                t_s,
                message_id,
                "Critical",
                text.format(unit=unit),
                unit,
                "failed",
                "ok",
                "hardware",
            )
        message_id, text = good
        return Event(
            t_s, message_id, "OK", text.format(unit=unit), unit, "ok", "failed", "hardware"
        )


HARDWARE_MESSAGES = {
    "fan": (
        ("FAN0001", "The {unit} RPM is less than the lower critical threshold."),
        ("FAN0000", "The {unit} RPM is within range."),
    ),
    "psu": (
        ("PSU0003", "The power input for {unit} is lost."),
        ("PSU0001", "The power input for {unit} is restored."),
    ),
    "dimm": (
        ("MEM0001", "Multi-bit memory errors detected on the memory device at {unit}."),
        ("MEM0000", "The memory device at {unit} is operating correctly."),
    ),
    "drive": (
        ("PDR1001", "Fault detected on the drive in {unit}."),
        ("PDR1000", "The drive in {unit} is operating normally."),
    ),
}
