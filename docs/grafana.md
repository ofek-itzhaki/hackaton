# Grafana alert history in Relay

## Connect Grafana MCP for investigations

1. Run `uv run alembic upgrade head` in `backend/`. Use a stable `CONNECTION_KEY` in the root `.env` when storing a bearer token. Restart the backend after changing settings.
2. Run the [Grafana MCP server](https://github.com/grafana/mcp-grafana) in Streamable HTTP mode with read-only Grafana permissions. Scope the server credentials and data sources to the intended datacenter. The server itself needs access to Grafana.
3. In **Devices → Monitoring**, choose **Connect** for the datacenter. Enter the URL of Grafana and the MCP endpoint accessible from Relay, for example `https://mcp.example.org/mcp`. The MCP endpoint is optional: without it Relay still polls alerts and logs, and Atlas reads nothing from Grafana. The optional token authenticates Relay to MCP. It is distinct from the Grafana polling token. Use TLS for remote connections. Only give trusted operators access to the connection settings.
4. Supply the Loki, Prometheus-compatible Mimir and Tempo data source UIDs if the server cannot choose a default. Save, then use **Test connection** to list supported read-only tools. This checks the MCP catalog. It does not test individual data source permissions.
5. With `AGENT_ENGINE=llm` and the investigation model configured, open an incident with a component or service and start a review. Atlas may choose any available signal. The offline rules engine does not call MCP.

Each datacenter has one Grafana endpoint. Relay polls the Grafana URL for alerts and logs. Only the MCP endpoint receives tool requests. The three fixed queries use the ten minutes ending at the live impact sample or the incident opening when that sample is unavailable. The model can request 1–30 minutes.

| Signal | Read-only MCP tool | Expected instrumentation |
|---|---|---|
| Logs | `query_loki_logs` | Loki label `service_name` matching the incident service, or `relay-simulations` JSON logs with a `component` field |
| Metrics | `query_prometheus` | Mimir `up` or `http_requests_total` with a `job` label matching the service and a `code` label for HTTP errors |
| Traces | `search_tempo_traces` | Tempo spans with `resource.service.name` matching the incident service and error status |

Results may be stored with the investigation and sent to its model. Use sanitized telemetry. No matching series, traces or logs is not evidence of recovery.

## Alert ingestion

Relay reads Grafana from the backend. No contact point or notification policy is needed.
Grafana must expose alert state history at `GET /api/annotations?type=alert&tags=project%3Arelay`.
This integration reads annotations only. A Grafana installation that stores its history exclusively in Loki needs a different reader.

## Enable polling

1. Run `uv run alembic upgrade head` from `backend/` against the target database, then `make dev` at the repository root. Use one polling worker per database.
2. In **Devices → Monitoring**, choose **Connect** for the datacenter and enter its Grafana URL, for example `http://10.0.70.34:3000`. Relay reads it from the next poll, without a restart. Datacenters that share one Grafana poll it once. Disconnect every datacenter to stop polling.
3. Use HTTPS and a read-only `GRAFANA_TOKEN` in `.env` when Grafana requires authentication. The token in the form is for MCP only. The default `GRAFANA_POLL_SECONDS=10` sets the wait between reads. `GRAFANA_POLLING=false` disables polling; the offline demo sets it. Use `make demo` for synthetic `make alert` scenarios without incident IDs.
4. Inspect `GET /api/alerts` and select **Investigation menu → Alerts** in a case. While polling is enabled the manual webhook refuses every delivery. With `DEMO=true` it accepts demo deliveries with explicit incident IDs.

## What is stored

The first read covers the last minute. Subsequent reads resume from `poll_positions` with a one-minute overlap, advancing by at most an hour per read. A failed read leaves the checkpoint in place. Recovery depends on Grafana retaining the relevant history.

The `alerts` table records each transition to Alerting as `firing` and each return from Alerting or Recovering to Normal as `resolved`. Intermediate states are ignored. An annotation replay does not start another investigation. Recovery updates the alert while leaving incident closure to the operator.

Set the rule labels `project=relay`, `component` and `severity`. The component must match an ID in `backend/app/data/topology.json` to join a case automatically. By default a critical alert can open a case. A warning can join an open case. Unknown components stay available for correlation. Alert matching can also use Jev when a key is configured.

## Classify simulator log events

1. Run the database upgrade above before starting Relay. Use one polling worker per database.
2. In **Devices → Monitoring**, open **Data source UIDs** and set **Loki** to the simulator's data source, for example `loki`. The Grafana identity needs query access to that datasource. Leave the UID empty to disable this pipeline.
3. To send selected simulator fields to TypeSafe System One, set `CLASSIFY_LOG_EVENTS=true` and supply `JEV_API_KEY` via the local environment. Restart the backend. The same key also enables existing alert matching independently of this switch.
4. Start a network simulation. Open [stored events](http://127.0.0.1:8010/api/log-events) and filter with `?telemetry_run_id=<simulator run ID>&limit=100`. The API serves up to 500 rows, newest first. Reading it makes no external requests.

The backend queries the Grafana datasource proxy for the simulator dashboard's six event kinds (`anomaly`, `syslog`, `journal`, `pressure`, `ha_event`, `ems`). Only simulated `relay.v1` records from the four lab sources qualify. The first poll covers the last hour with a one-minute overlap. Later polls resume from `log_cursors`, advancing only after the events are saved. Replayed records keep their original classification. Raw lines, arbitrary labels, run IDs and timestamps are excluded from the classifier request. It receives source, component, kind and selected structured fields such as state, port, metric and value.

`log_events` holds pending work and results. With classification disabled, events stay pending until enabled. Each classification yields a category (network, host, gateway, storage, recovery or other) and confidence. A failed request retries after 30, 60, 120 and 240 seconds. Five failed attempts leave the event marked `failed`. A worker crash releases the claim after one minute and may repeat a model call. Events are retained until explicitly removed.

## Follow a log event into an incident

With a Grafana and Loki UID in Devices → Monitoring and classification (step 3 above) enabled, the backend also delivers classified faults and recoveries, including existing records, through the incident matcher. It delivers up to 25 events per `GRAFANA_POLL_SECONDS`, oldest first. As with Grafana alerts, the event's component must match an ID in `backend/app/data/topology.json` to join a case. Open Events on the incident or check `incident_id` in `GET /api/log-events`. The log ID is also the delivery ID in `GET /api/alerts`. The classification confidence is independent of the incident match score.

A down port, down or failed state, or explicit critical, emergency or alert severity maps to critical. Other fault signals map to warning. The existing severity setting controls which unmatched faults open a case and start an investigation. Warnings can join an open case or wait for a related critical delivery. Informational `other` records stay in the log. A recovery updates the matching signal within its simulator run and leaves incident closure to the operator.

Simulator lab rules use physical component names. Relay maps ciscowin01/02 to SRV-01/02 and netapp1/2 to NA-01/02. The original name remains in `lab_component`. When both sides identify a simulator run, different runs cannot match. The same run alone is insufficient to match two faults.

## Read events for correlation

```python
import httpx

params = {"since": "2026-12-21T08:00:00Z", "until": "2026-12-21T09:00:00Z", "limit": 200}
with httpx.Client(base_url="http://127.0.0.1:8010") as client:
    events = []
    while True:
        page = client.get("/api/alerts", params=params).raise_for_status().json()
        events.extend(page)
        if len(page) < params["limit"]:
            break
        params["after"] = page[-1]["id"]
```

Use a fixed receipt-time window for each scan. The lower bound is inclusive and the upper bound exclusive. Include a timezone. The default window is the last hour. All assignments are returned by default. Add `unassigned=true` for only unmatched rows.

Deduplicate by `id`. Use `changed_at` and `annotation_id` for Grafana chronology, since many changes can share one `received_at`. Group by `fingerprint` and `starts_at` to pair firing with recovery. The latest state per alert is available from `GET /api/incidents/{id}/alerts`. Real alert ingestion is independent of the investigation's `MEASUREMENTS` setting, which defaults to live data and to recorded data with `DEMO=true`.
