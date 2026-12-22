# Alerts and incidents

Read [the shared rules](../../../../AGENTS.md) first. The flow is in "How an alert becomes a report".

**Files**
- `router.py` receives the alert and starts the run. It translates HTTP and nothing else.
- `investigation.py` is the run itself: snapshot, agent, archive, events. Work that continues after the response goes there.
- `alerts.py` will implement `AlertLog` and `matching.py` will implement `AlertMatcher`. Both contracts are in `contracts/incidents.py`. Connect them in `service.py` and `core/dependencies.py`.

**Storing alerts**
- A real alert has no `incident_id`. It has `alertname`, `severity`, `component`, and sometimes `port` or `svc`. See `scripts/alert.py`.
- Store every alert in the `alerts` table before deciding anything, of every severity, firing and resolved. The key is the fingerprint, the start time and the status, so a repeated delivery changes nothing.
- With `DEMO=true`, an alert that carries `incident_id` joins that incident and controls its status. The demo and the browser tests use it. Without the demo the label has no effect: the alert is matched like any other, and while polling is on the webhook refuses every manual alert.
- The example incidents INC-0043 to INC-0045 are seeded by `app/demo/examples.py`, only with `DEMO=true` and recorded measurements. Never attach an unknown alert to a default incident.

**Matching**
- Candidates are the incidents whose last alert, or resolution, is at most `MATCH_FAR_S` old. With no candidate the matcher is not called, and an alert of `INCIDENT_SEVERITY` opens a new incident.
- Score by structure first: the same fingerprint, the same component, a neighbor in the service mapping, the same path, the same site. This costs nothing and can be tested.
- Ask the model only when the score is close to the limit, and only with `AGENT_ENGINE=llm`. Give it the alerts as data. One question, one typed answer, through `llm.ask`.
- Compare the confidence with `MATCH_NEAR_CONFIDENCE` up to `MATCH_NEAR_S`, and with `MATCH_FAR_CONFIDENCE` after it. Measure the age from the last alert that joined, not from the opening. A fault that lasts two hours stays one incident.
- An alert that joins a resolved incident reopens it. Store the confidence and the reason with the alert, so the screen can show why it joined.
- The columns exist: `alerts.severity`, `component`, `confidence`, `reason`, `seen_by`, and `incidents.last_alert_at`, `resolved_at`, `resolved_by`. Fill `last_alert_at` whenever an alert joins.
- When an incident opens, look again at the unattached alerts of the last `MATCH_NEAR_S`. A warning often arrives a few seconds before the critical alert it belongs to.
- A new incident starts as `unknown`. The investigation classifies it.

**Steering**
- `AlertLog.take(incident_id, run_id)` returns the alerts no investigation has read and marks them. `investigation.py` passes it to the agent as `news`.
- An alert that joins while a run is `running` starts nothing. The agent reads it at its next `news()`.
- An alert that joins when no run is running starts one only if it names a component that no investigation has seen. Otherwise it is stored and shown.
- When a run ends and unread alerts name a new component, start one more run. Mark the others as read.

**Recovery**
- A `resolved` alert does not prove recovery. Grafana also sends it when measurements stop.
- Resolve an incident after three consecutive healthy samples.

**Runs and events**
- `seq` rises by one within a run, and the last event is `investigation.completed` or `investigation.failed`. A client reconnects with `Last-Event-ID`.
- Save the report before the last event. That event makes the screen read it.
- A restart stops running investigations and marks them failed.
