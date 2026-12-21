"""Read Grafana alert state transitions, including ones no longer firing."""

import hashlib
import json
import re
from datetime import UTC, datetime

import httpx
from pydantic import BaseModel, Field, TypeAdapter

from app.contracts.incidents import PolledAlert
from app.core.errors import Unavailable


class Annotation(BaseModel):
    text: str = ""
    id: int
    time: int = Field(ge=0)
    alertUID: str
    alertName: str
    tags: list[str]
    newState: str
    prevState: str


LAB_NAMES = {"ciscowin01": "SRV-01", "ciscowin02": "SRV-02", "netapp1": "NA-01", "netapp2": "NA-02"}


def normalize_lab(row: Annotation, labels: dict[str, str]) -> None:
    """Lab Prometheus rules use physical names, while the inventory uses replay IDs."""
    if not row.alertUID.startswith("relay-lab-") or labels.get("job") != "relay-simulations":
        return
    if component := LAB_NAMES.get(labels.get("component", "")):
        labels["lab_component"] = labels["component"]
        labels["component"] = component
    if path := labels.get("service_path"):
        labels.setdefault("svc", path)
    if run := labels.get("run_id"):
        labels["telemetry_run_id"] = run
    # Grafana can truncate the sorted tag list before severity on wide lab series.
    if "severity" not in labels:
        values = re.findall(r"(?:\{|, )severity=(critical|warning)(?=, |\})", row.text)
        if len(values) == 1:
            labels["severity"] = values[0]


async def read_changes(client: httpx.AsyncClient, start: int, end: int) -> list[PolledAlert]:
    """Grafana returns newest first. Split full time ranges to avoid skipping older rows."""
    response = await client.get(
        "/api/annotations",
        params={
            "type": "alert",
            "tags": "project:relay",
            "from": start,
            "to": end,
            "limit": 1000,
        },
    )
    response.raise_for_status()
    rows = TypeAdapter(list[Annotation]).validate_json(response.content)
    if len(rows) >= 1000:
        if start == end:
            raise Unavailable("Too many Grafana changes in a single millisecond")
        middle = (start + end) // 2
        return await read_changes(client, start, middle) + await read_changes(
            client, middle + 1, end
        )
    result = []
    for row in sorted(rows, key=lambda r: (r.time, r.id)):
        labels = dict(tag.split(":", 1) for tag in row.tags if ":" in tag)
        if labels.get("project") != "relay":
            continue
        # A Grafana label must never select the demo's explicit incident path.
        labels.pop("incident_id", None)
        labels.setdefault("alertname", row.alertName)
        if row.newState == "Alerting":
            status = "firing"
        elif row.newState == "Normal" and row.prevState in ("Alerting", "Recovering"):
            status = "resolved"
        else:
            continue
        identity = json.dumps([str(client.base_url), row.alertUID, labels], sort_keys=True)
        normalize_lab(row, labels)
        at = datetime.fromtimestamp(row.time / 1000, UTC).isoformat(timespec="milliseconds")
        result.append(
            PolledAlert(
                annotation_id=row.id,
                changed_at=at,
                startsAt=at,
                fingerprint=hashlib.sha256(identity.encode()).hexdigest(),
                status=status,
                labels=labels,
            )
        )
    return result
