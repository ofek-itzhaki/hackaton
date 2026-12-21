"""make doctor. Checks the local setup without printing secrets or generating tokens."""

import asyncio
import sys

from app.core.checks import run_checks
from app.core.config import Settings
from app.core.database import database
from app.core.devices import Devices
from app.core.llm import LLM
from app.core.telemetry import Telemetry
from app.modules.connections import service as connections
from app.modules.integrations import service as integrations


async def main():
    cfg = Settings()
    print(f"measurements {cfg.measurements}\nagent        {cfg.agent_engine}")
    db = database(cfg)
    llm = LLM(cfg)
    telemetry = Telemetry(cfg.telemetry_url, cfg.telemetry_timeout_s)
    devices = connections.build(settings=cfg, db=db, devices=Devices())
    measured = integrations.build(settings=cfg, telemetry=telemetry, connections=devices)
    try:
        checks = await run_checks(cfg, db, telemetry, llm, everything=True, metrics=measured.check)
    finally:
        await llm.close()
        db.dispose()
    for c in checks:
        state = (
            "ok" if c.ok else "FAILED" if c.required else "not ready, not used by these settings"
        )
        print(f"{c.name:<12} {state}  ({c.detail})")
    if not cfg.webhook_token:
        print("webhook      open. Set WEBHOOK_TOKEN before listening outside this computer")
    sys.exit(any(c.required and not c.ok for c in checks))


if __name__ == "__main__":
    asyncio.run(main())
