# Grafana alert history in Relay

Relay reads Grafana from the backend. No contact point or notification policy is needed.
Grafana must expose alert state history at `GET /api/annotations?type=alert&tags=project%3Arelay`.
This integration reads annotations only. A Grafana installation that stores its history exclusively in Loki needs a different reader.

## Enable polling

1. Set `GRAFANA_URL=http://127.0.0.1:3000` in the repository's local `.env` for a Grafana instance on the backend host. Use HTTPS and a read-only `GRAFANA_TOKEN` when authenticating remotely. Keep secrets out of labels and version control.
2. Run `uv run alembic upgrade head` from `backend/` against the target database before restarting Relay. Use one polling worker per database.
3. Run `make dev` at the repository root. The default `GRAFANA_POLL_SECONDS=10` sets the wait between reads. Leave the URL unset to disable polling. The offline demo disables it explicitly. Use `make demo` for synthetic `make alert` scenarios without incident IDs.
4. Inspect `GET /api/alerts` and select **Investigation menu → Alerts** in a case. While polling is enabled the manual webhook accepts only demo deliveries with explicit incident IDs.

## What is stored

The first read covers the last minute. Subsequent reads resume from `poll_positions` with a one-minute overlap, advancing by at most an hour per read. A failed read leaves the checkpoint in place. Recovery depends on Grafana retaining the relevant history.

The `alerts` table records each transition to Alerting as `firing` and each return from Alerting or Recovering to Normal as `resolved`. Intermediate states are ignored. An annotation replay does not start another investigation. Recovery updates the alert while leaving incident closure to the operator.

Set the rule labels `project=relay`, `component` and `severity`. The component must match an ID in `backend/app/data/topology.json` to join a case automatically. Vendor names are never used for matching. By default a critical alert can open a case. A warning can join an open case on the same site and path. Unknown components stay available for correlation. This is basic grouping. No correlation model runs here.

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

Deduplicate by `id`. Use `changed_at` and `annotation_id` for Grafana chronology, since many changes can share one `received_at`. Group by `fingerprint` and `starts_at` to pair firing with recovery. The latest state per alert is available from `GET /api/incidents/{id}/alerts`. Real alert ingestion is independent of the investigation's `MEASUREMENTS` setting, which defaults to recorded data.
