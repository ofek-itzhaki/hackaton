"""make doctor. Checks the local setup without printing secrets or generating tokens."""

import asyncio
import sys

from app.core.checks import run_checks
from app.core.config import Settings
from app.core.database import database
from app.core.llm import LLM
from app.core.telemetry import Telemetry


async def main():
    cfg = Settings()
    print(f"measurements {cfg.measurements}\nagent        {cfg.agent_engine}")
    db = database(cfg)
    llm = LLM(cfg)
    try:
        checks = await run_checks(
            cfg, db, Telemetry(cfg.telemetry_url, cfg.telemetry_timeout_s), llm, everything=True
        )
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
