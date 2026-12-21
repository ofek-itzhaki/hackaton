"""Poll separately from the investigations so a slow check cannot delay ingestion."""

import asyncio
import hashlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import httpx
from pydantic import ValidationError
from sqlalchemy import Engine, insert, select, update
from sqlalchemy.exc import OperationalError

from app.contracts.connections import GrafanaSource
from app.contracts.incidents import IncidentProvider, PolledAlert, Run
from app.core.config import Settings
from app.core.dependencies import Services
from app.core.errors import Unavailable
from app.core.grafana import GrafanaClients
from app.modules.incidents.investigation import investigate
from app.modules.incidents.log_delivery import deliver
from app.modules.incidents.models import poll_positions

Reader = Callable[[httpx.AsyncClient, int, int], Awaitable[list[PolledAlert]]]


async def poll_once(
    client: httpx.AsyncClient, db: Engine, repo: IncidentProvider, read: Reader, now_ms: int
) -> list[Run]:
    source = hashlib.sha256(str(client.base_url).encode()).hexdigest()
    position = poll_positions.c.source == source
    with db.connect() as c:
        previous = c.scalar(select(poll_positions.c.through_ms).where(position))
    # Re-read one minute for late writes. Persist even the first window before
    # contacting Grafana so an outage during startup cannot lose the interval.
    if previous is None:
        previous = now_ms
        with db.begin() as c:
            c.execute(insert(poll_positions).values(source=source, through_ms=previous - 60000))
    end = min(now_ms, previous + 3600000)
    if end < previous:
        return []
    changes = await read(client, max(0, previous - 60000), end)
    results = await asyncio.to_thread(repo.receive, list(changes)) if changes else []
    runs = [run for run, created in results if created]
    # The idempotent alert transaction commits first. Replaying a window is safe.
    with db.begin() as c:
        c.execute(
            update(poll_positions)
            .where(position, poll_positions.c.through_ms < end)
            .values(through_ms=end)
        )
    return runs


@asynccontextmanager
async def poll_alerts(
    settings: Settings, db: Engine, deps: Services, read: Reader
) -> AsyncIterator[GrafanaClients | None]:
    """Polls every Grafana that Devices → Monitoring names. A change there applies on the
    next read, without a restart."""
    if not settings.grafana_polling:
        yield None
        return
    clients = GrafanaClients(settings.grafana_token)
    tasks: set[asyncio.Task] = set()

    async def alerts(sources: list[GrafanaSource]) -> list[Run]:
        runs: list[Run] = []
        for url in dict.fromkeys(source.url for source in sources):
            # One unreachable Grafana does not hold back the others.
            try:
                now = time.time_ns() // 1000000
                runs += await poll_once(clients.get(url), db, deps.incidents, read, now)
            except (httpx.HTTPError, ValidationError, ValueError, Unavailable) as exc:
                logging.warning("Grafana poll failed (%s), retrying", type(exc).__name__)
        return runs

    async def worker(logs: bool = False) -> None:
        while True:
            try:
                sources = await asyncio.to_thread(deps.connections.grafana_sources)
                if not logs:
                    runs = await alerts(sources)
                elif any(source.loki_uid for source in sources):
                    runs = await asyncio.to_thread(deliver, deps.log_events, deps.incidents)
                else:
                    runs = []
                for run in runs:
                    task = asyncio.create_task(investigate(deps, run))
                    tasks.add(task)
                    task.add_done_callback(tasks.discard)
            except (OperationalError, Unavailable) as exc:
                logging.warning(
                    "%s failed (%s), retrying",
                    "Log correlation" if logs else "Grafana poll",
                    type(exc).__name__,
                )
            await asyncio.sleep(settings.grafana_poll_seconds)

    loops = [asyncio.create_task(worker()), asyncio.create_task(worker(logs=True))]
    try:
        yield clients
    finally:
        for loop in loops:
            loop.cancel()
        await asyncio.gather(*loops, return_exceptions=True)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await clients.close()
