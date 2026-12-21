# Map

Read [the shared rules](../../../../AGENTS.md) first.

- `build(snapshot)` turns a snapshot into devices and links. It makes no request, so a stored snapshot always draws the same map.
- A link with origin `lldp` was reported by a device. Links from servers to services come from the service mapping and say so. Never draw a cable that nobody reported.
- In the network fault, LLDP has no neighbors before second 90. That is missing data, not a disconnected cable.
- Every device of the lab design in `app/data/architecture.json` is always returned, the same devices the Devices page draws. One that was not measured has the status `unknown`, never `healthy`. Design cables have the origin `lab design`.
