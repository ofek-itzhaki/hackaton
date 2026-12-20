# Map

Read [the shared rules](../../../../AGENTS.md) first.

- `build(snapshot)` turns a snapshot into devices and links. It makes no request, so a stored snapshot always draws the same map.
- A link with origin `lldp` was reported by a device. Links from servers to services come from the service mapping and say so. Never draw a cable that nobody reported.
- In the network fault, LLDP has no neighbors before second 90. That is missing data, not a disconnected cable.
- The current code expects every device to be present. Make it accept a partial snapshot and mark the rest as not measured before connecting live data.
