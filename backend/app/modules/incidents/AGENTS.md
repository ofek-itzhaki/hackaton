# Alerts and incidents

Read [the shared rules](../../../../AGENTS.md) first.

**Grafana alerts**
- A real alert has no `incident_id`. It has `alertname`, `severity`, `component`, and sometimes `port` or `svc`. See `scripts/alert.py`.
- Today an alert without `incident_id` is attached to INC-0043. This is a leftover of the demo and the first thing to replace.
- One fault sends several alerts. Attach them to the one open incident of the same site and path, and start one investigation.
- Store every alert in the `alerts` table, also when it matches nothing. Never attach an unknown alert to a default incident.
- A repeated delivery returns the same run. The `dedup` column enforces it.
- A new incident starts as `unknown`. The investigation classifies it.

**Recovery**
- A `resolved` alert does not prove recovery. Grafana also sends it when measurements stop.
- Resolve an incident after three consecutive healthy samples.

**Runs and events**
- `seq` rises by one within a run, and the last event is `investigation.completed` or `investigation.failed`. A client reconnects with `Last-Event-ID`.
- Save the report before the last event. That event makes the screen read it.
- A restart stops running investigations and marks them failed.
