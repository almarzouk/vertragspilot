"""Background worker: drains the extraction queue and runs the scheduled jobs (daily reminders at 06:30 Berlin,
demo reset at DEMO_RESET_TIME when DEMO_MODE is on). The job_runs table makes every scheduled job run once per day,
even if a second worker is started by mistake."""

import logging
import signal
import time as _time
from datetime import datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import get_settings
from app.core.db import session_scope
from app.models import JobRun
from app.modules.extraction.pipeline import claim_next, process

log = logging.getLogger("vertragspilot.worker")
BERLIN = ZoneInfo("Europe/Berlin")
_stop = False


def _claim_daily(name: str, day) -> bool:
    with session_scope() as db:
        res = db.execute(insert(JobRun).values(name=name, run_on=day, result={}).on_conflict_do_nothing().returning(JobRun.name))
        return res.first() is not None


def _finish(name: str, day, result: dict) -> None:
    with session_scope() as db:
        jr = db.scalar(select(JobRun).where(JobRun.name == name, JobRun.run_on == day))
        if jr:
            jr.result, jr.finished_at = result, datetime.now(BERLIN)


def scheduled() -> None:
    s = get_settings()
    now = datetime.now(BERLIN)
    today = now.date()
    if s.demo_mode:
        hh, mm = (int(x) for x in s.demo_reset_time.split(":"))
        if now.time() >= time(hh, mm) and _claim_daily("demo_reset", today):
            from app.seed.seeder import reset

            log.info("demo reset starting")
            with session_scope() as db:
                out = reset(db, today)
            out.pop("private_password", None)
            _finish("demo_reset", today, {"ok": True})
            log.info("demo reset done: %s", out["tenants"])
    if now.time() >= time(6, 30) and _claim_daily("daily_deadlines", today):
        from app.modules.deadlines.service import run_daily

        with session_scope() as db:
            stats = run_daily(db, today)
        _finish("daily_deadlines", today, stats)
        log.info("daily deadlines: %s", stats)


def drain() -> int:
    n = 0
    while not _stop:
        with session_scope() as db:
            job = claim_next(db)
            if job is None:
                return n
            process(db, job)
        n += 1
    return n


def main() -> None:
    def handle(*_: object) -> None:
        global _stop
        _stop = True

    signal.signal(signal.SIGTERM, handle)
    signal.signal(signal.SIGINT, handle)
    log.info("worker started")
    last_sched = 0.0
    while not _stop:
        try:
            drain()
            if _time.monotonic() - last_sched > 60:
                last_sched = _time.monotonic()
                scheduled()
        except Exception:
            log.exception("worker loop error")
        _time.sleep(2)
    log.info("worker stopped")
