"""Poll separately from the investigations so a slow check cannot delay ingestion."""

import asyncio
import hashlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError
from sqlalchemy import Engine, insert, select, update
from sqlalchemy.exc import OperationalError

from app.contracts.incidents import IncidentProvider, PolledAlert, Run
from app.core.config import Settings
from app.core.dependencies import Services
from app.core.errors import Unavailable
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
) -> AsyncIterator[httpx.AsyncClient | None]:
    if not settings.grafana_url:
        yield None
        return
    endpoint = urlsplit(settings.grafana_url)
    if (
        endpoint.scheme not in ("http", "https")
        or not endpoint.hostname
        or endpoint.username
        or endpoint.query
        or endpoint.fragment
    ):
        raise ValueError("Use a Grafana HTTP(S) URL without credentials, query or fragment")
    headers = {}
    if settings.grafana_token:
        if endpoint.scheme != "https" and endpoint.hostname not in (
            "127.0.0.1",
            "localhost",
            "::1",
        ):
            raise ValueError("Use HTTPS for remote authenticated Grafana")
        headers["Authorization"] = "Bearer " + settings.grafana_token.get_secret_value()
    async with httpx.AsyncClient(
        base_url=settings.grafana_url, headers=headers, timeout=8
    ) as client:
        tasks: set[asyncio.Task] = set()

        async def worker(logs: bool = False) -> None:
            while True:
                try:
                    runs = (
                        await asyncio.to_thread(deliver, db, deps.log_feed, deps.incidents)
                        if logs
                        else await poll_once(
                            client, db, deps.incidents, read, time.time_ns() // 1000000
                        )
                    )
                    for run in runs:
                        task = asyncio.create_task(investigate(deps, run))
                        tasks.add(task)
                        task.add_done_callback(tasks.discard)
                except (httpx.HTTPError, ValidationError, OperationalError, Unavailable) as exc:
                    logging.warning(
                        "%s failed (%s), retrying",
                        "Log correlation" if logs else "Grafana poll",
                        type(exc).__name__,
                    )
                await asyncio.sleep(settings.grafana_poll_seconds)

        loops = [asyncio.create_task(worker())]
        if settings.loki_datasource_uid:
            loops.append(asyncio.create_task(worker(logs=True)))
        try:
            yield client
        finally:
            for loop in loops:
                loop.cancel()
            await asyncio.gather(*loops, return_exceptions=True)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
