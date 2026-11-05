"""Run the scheduled maintenance jobs once:

    python -m app.jobs.auto_close

Schedule it (cron / systemd timer / Windows Task Scheduler / Supabase scheduled function) every
5-15 minutes, or set AUTO_CLOSE_INTERVAL_SECONDS for the API to run it in-process.
Does: automatic closure of resolved tickets (with prior notice) and bookkeeping of expired
break-glass sessions.
"""
import asyncio
import json
import logging

from app import db as dbmod
from app.services import auto_close, break_glass

log = logging.getLogger("cvts.jobs")


async def run_once() -> dict:
    async with dbmod.SessionLocal() as s:
        result = await auto_close.run_auto_close(s)
    async with dbmod.SessionLocal() as s:
        result["break_glass_sessions_expired"] = await break_glass.close_expired_sessions(s)
        await s.commit()
    return result


async def loop(interval_seconds: int) -> None:
    while True:
        try:
            log.info("maintenance pass: %s", await run_once())
        except Exception:  # noqa: BLE001 - keep the loop alive
            log.exception("maintenance pass failed")
        await asyncio.sleep(interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(asyncio.run(run_once())))
