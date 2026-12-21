"""Sends the alerts that Grafana raises for one scenario. No Grafana needed.

make alert CASE=network            the alerts of the scenario, as new ones
make alert CASE=network RESOLVED=1 the same alerts, resolved

The labels follow ops/grafana_alerts.py in the telemetry repository. There is no incident_id.
"""

import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

CRC = ("Cisco rising CRC errors", "warning", {"component": "SW-01", "port": "Eth1/7"})
WRITE = ("Slow storage write", "critical", {"component": "SRV-01", "svc": "files-a"})
PORT = ("Cisco port down", "critical", {"component": "SW-01", "port": "Eth1/7"})
# The lab's HA member rule also reports the affected member directly.
STANDBY = ("Standby gateway down", "critical", {"component": "CP-02"})
CASES = {"network": [CRC, WRITE], "server": [WRITE], "port": [PORT], "ha": [STANDBY]}
LAST = Path(__file__).resolve().parents[1] / ".last-alert.json"


def main():
    case = sys.argv[1] if len(sys.argv) > 1 else "network"
    if case not in CASES:
        raise SystemExit("CASE must be one of: " + ", ".join(CASES))
    resolved = bool(os.getenv("RESOLVED"))
    starts = json.loads(LAST.read_text()) if LAST.exists() else {}
    if not resolved:
        starts[case] = datetime.now(UTC).isoformat()
        LAST.write_text(json.dumps(starts))
    if case not in starts:
        raise SystemExit("Send the alert first, then resolve it")
    alerts = []
    for title, severity, where in CASES[case]:
        labels = {"alertname": title, "severity": severity, "project": "relay", **where}
        key = json.dumps(labels, sort_keys=True).encode()
        alerts.append(
            {
                "status": "resolved" if resolved else "firing",
                "fingerprint": hashlib.sha256(key).hexdigest()[:16],
                "startsAt": starts[case],
                "labels": labels,
            }
        )
    headers = {"Content-Type": "application/json"}
    token = os.getenv("WEBHOOK_TOKEN")
    env_file = LAST.with_name(".env")
    if token is None and env_file.is_file():
        from dotenv import dotenv_values

        token = dotenv_values(env_file).get("WEBHOOK_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    url = f"http://127.0.0.1:{os.getenv('API_PORT', '8010')}/api/webhooks/grafana"
    request = urllib.request.Request(url, json.dumps({"alerts": alerts}).encode(), headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            print(response.status, response.read().decode())
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"{exc.code} {exc.read().decode()}") from None
    except urllib.error.URLError:
        raise SystemExit(f"Relay does not answer at {url}. Start it with make dev") from None


if __name__ == "__main__":
    main()
