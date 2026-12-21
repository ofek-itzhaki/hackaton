"""Publish a finished investigation to the configured ServiceNow assignment group."""

import asyncio
import logging
import re
import time

import httpx

from app.contracts.agent import ConclusiveReport, Report
from app.contracts.incidents import IncidentProvider
from app.core.config import Settings
from app.core.errors import NotFound

log = logging.getLogger(__name__)


def description(report: ConclusiveReport) -> str:
    # Send the readable report. Raw tool responses can contain logs and private data.
    lines = [f"Relay {report.incident_id} / {report.run_id}", f"Assessment: {report.scenario}"]
    for finding in report.findings:
        label = "Conclusion: " if finding.tool == report.decisive_tool else ""
        lines.extend(["", label + finding.title, finding.text])
        if finding.tool:
            lines.append(f"Source: {finding.tool}")
        if finding.question:
            lines.extend([finding.question, finding.answer])
    label = "Recovery" if report.checks is None else "Recommendation"
    lines.extend(["", f"{label}: {report.recovery}"])
    if report.next_check:
        lines.append(f"Next check: {report.next_check.label}")
    if report.missing:
        lines.append("Not checked: " + "; ".join(report.missing))
    if report.confirmed_cause:
        lines.append(f"Confirmed cause: {report.confirmed_cause}")
    return "\n".join(lines)


class Ticketing:
    def __init__(self, cfg: Settings, incidents: IncidentProvider) -> None:
        self.cfg = cfg
        self.incidents = incidents
        self.lock = asyncio.Lock()
        self._token = ""
        self._expires = 0.0

    async def _authorize(self, client: httpx.AsyncClient, base: str) -> None:
        cfg = self.cfg
        if cfg.snow_client_id and cfg.snow_client_secret:
            now = time.monotonic()
            if not self._token or now >= self._expires:
                response = await client.post(
                    base + "/oauth_token.do",
                    data={
                        "grant_type": "client_credentials",
                        "client_id": cfg.snow_client_id,
                        "client_secret": cfg.snow_client_secret.get_secret_value(),
                        "scope": cfg.snow_scope,
                    },
                )
                response.raise_for_status()
                data = response.json()
                token = data.get("access_token") if isinstance(data, dict) else None
                if not isinstance(token, str) or not token.strip():
                    raise ValueError("Missing OAuth access token")
                self._expires = now + int(str(data.get("expires_in", 0))) - 60
                self._token = token
            client.headers["Authorization"] = f"Bearer {self._token}"
        elif cfg.snow_token:
            client.headers["Authorization"] = f"Bearer {cfg.snow_token.get_secret_value()}"
        else:
            raise ValueError("Missing credentials")

    async def publish(self, report: Report) -> None:
        cfg = self.cfg
        if not cfg.snow_enabled or not isinstance(report, ConclusiveReport):
            return
        # Live rules can establish a fault even when unrelated devices are unconnected.
        partial_live = (
            cfg.agent_engine == "rules"
            and cfg.measurements == "live"
            and report.status == "partial"
        )
        if (
            (report.status != "complete" and not partial_live)
            or not report.recovery.strip()
            or not report.run_id
        ):
            return
        # Firewall HA belongs to Networking, including installations with a legacy HA group.
        route = "network" if report.scenario == "ha" else report.scenario
        group = cfg.snow_groups.get(route)
        if not group or not cfg.snow_instance:
            log.warning(
                "Ticket withheld for %s: missing route or configuration", report.incident_id
            )
            return
        if not re.fullmatch(r"INC-[0-9]+", report.incident_id):
            return
        key = f"{cfg.snow_source}:{report.incident_id}"
        base = f"https://{cfg.snow_instance}.service-now.com"
        url = base + "/api/now/table/incident"

        async def exists(client: httpx.AsyncClient) -> bool:
            existing = await client.get(
                url,
                params={
                    "sysparm_query": f"correlation_id={key}",
                    "sysparm_fields": "sys_id",
                    "sysparm_limit": 1,
                },
            )
            existing.raise_for_status()
            data = existing.json()
            if not isinstance(data, dict) or not isinstance(data.get("result"), list):
                raise ValueError("Invalid incident lookup")
            return bool(data["result"])

        try:
            async with self.lock, httpx.AsyncClient(timeout=30) as client:
                await self._authorize(client, base)
                if await exists(client):
                    return
                case = self.incidents.get(report.incident_id)
                latest = case.latest_run
                if case.status != "open" or not latest or latest.id != report.run_id:
                    return
                if latest.status != "completed":
                    return
                payload = {
                    "correlation_id": key,
                    "assignment_group": group,
                    "short_description": f"[Relay {case.id}] {report.scenario} - {case.title}"[
                        :160
                    ],
                    "description": description(report),
                }
                try:
                    response = await client.post(url, json=payload)
                    response.raise_for_status()
                except httpx.HTTPError:
                    # The server may have saved the incident before the response was lost.
                    if not await exists(client):
                        log.warning("Ticket delivery unconfirmed for %s", case.id)
        except (httpx.HTTPError, ValueError, NotFound) as exc:
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 401:
                # The token was revoked before it expired. Renew it for the next report.
                self._token = ""
            log.warning("Ticket delivery failed for %s", report.incident_id)
