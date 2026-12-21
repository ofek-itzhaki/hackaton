"""The console a person types faults into while the server runs."""

from .lab import UNITS
from .state import CPU_THRESHOLD_PCT, Machine

HELP = """Commands:
  fail <unit>      a unit fails: fan1..fan6, psu1, psu2, dimm-a1..dimm-b4, disk0, disk1
  down <port>      a port's link goes down: vmnic0, vmnic1, vmhba2, vmhba3
  flap <port>      a port goes down and up every 10 seconds
  cpu <percent>    CPU usage stays at this value, such as cpu 97
  off | on         the server powers off, or on again
  clear [<name>]   ends the fault of one unit, port or cpu, or all faults
  status           the faults that are active now
  help             this text"""


def _names() -> dict[str, str]:
    """Short names a person types, and the iDRAC names, to the unit they mean."""
    names = {unit.lower(): unit for unit in UNITS}
    for unit, kind in UNITS.items():
        suffix = unit.rsplit(".", 1)[-1].lower()
        names[f"{kind if kind != 'drive' else 'disk'}{suffix}"] = unit
        if kind == "dimm":
            names[f"dimm-{suffix}"] = unit
    return names


UNIT_NAMES = _names()


def apply(machine: Machine, line: str) -> str:
    """Runs one command and returns what to print."""
    words = line.strip().lower().split()
    if not words:
        return ""
    command, args = words[0], words[1:]
    ports = {p.name: p.name for p in machine.server.ports} | {
        p.fqdd.lower(): p.name for p in machine.server.ports
    }
    if command == "help":
        return HELP
    if command == "status":
        active = machine.active(machine.now_s())
        if not active:
            return "No fault is active."
        return "\n".join(
            f"{f.kind} {f.target}" + (f" {f.value:g}%" if f.value else "") for f in active
        )
    if command in ("off", "on") and not args:
        if command == "off":
            machine.start("power", "off")
            return f"{machine.server.host_name} is off."
        machine.clear("power")
        return f"{machine.server.host_name} is on."
    if command == "fail" and len(args) == 1:
        unit = UNIT_NAMES.get(args[0])
        if unit is None:
            return f"Unknown unit {args[0]}. Type help."
        machine.start(unit, "failed")
        return f"{unit} failed."
    if command in ("down", "flap") and len(args) == 1:
        port = ports.get(args[0])
        if port is None:
            return f"Unknown port {args[0]}. Type help."
        machine.start(port, "down" if command == "down" else "flapping")
        return f"{port} is {'down' if command == 'down' else 'flapping'}."
    if command == "cpu" and len(args) == 1:
        try:
            value = float(args[0])
        except ValueError:
            return "cpu takes a percent, such as cpu 97."
        if not 0 <= value <= 100:
            return "cpu takes a percent from 0 to 100."
        machine.start("cpu", "cpu_high", value=value)
        over = "over" if value > CPU_THRESHOLD_PCT else "under"
        return f"CPU usage is {value:g}%, {over} the {CPU_THRESHOLD_PCT}% threshold."
    if command == "clear" and len(args) <= 1:
        target = None
        if args:
            target = UNIT_NAMES.get(args[0]) or ports.get(args[0]) or args[0]
        ended = machine.clear(target)
        return f"Ended {ended} fault{'s' if ended != 1 else ''}."
    return "Unknown command. Type help."
