from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone

from croniter import croniter
from sqlalchemy import select

from api.models import Job
from cronflow.config import settings
from cronflow.database import SessionLocal
from cronflow.logging import configure_logging
from cronflow.redis_client import get_redis_client


configure_logging()
logger = logging.getLogger("cronflow.scheduler")


def should_enqueue(job: Job, now: datetime, poll_interval_s: int) -> tuple[bool, datetime | None]:
    if not job.is_active or job.deleted_at is not None:
        return False, None

    last_cron_tick = croniter(job.cron_expression, now).get_prev(datetime)
    if last_cron_tick.tzinfo is None:
        last_cron_tick = last_cron_tick.replace(tzinfo=timezone.utc)

    is_due = (now - last_cron_tick) <= timedelta(seconds=poll_interval_s)
    already_scheduled = job.last_scheduled_at is not None and job.last_scheduled_at >= last_cron_tick
    return is_due and not already_scheduled, last_cron_tick


def enqueue_due_jobs() -> int:
    queued = 0
    now = datetime.now(timezone.utc)
    redis_client = get_redis_client()

    with SessionLocal() as session:
        jobs = session.scalars(select(Job).where(Job.deleted_at.is_(None), Job.is_active.is_(True))).all()
        for job in jobs:
            due, last_cron_tick = should_enqueue(job, now, settings.scheduler_poll_interval_s)
            if not due or last_cron_tick is None:
                continue
            payload = json.dumps(
                {
                    "job_id": job.id,
                    "trigger_type": "scheduled",
                    "attempt": 0,
                    "enqueued_at": now.isoformat(),
                    "scheduled_for": last_cron_tick.isoformat(),
                }
            )
            redis_client.lpush(settings.redis_queue_name, payload)
            job.last_scheduled_at = last_cron_tick
            session.add(job)
            queued += 1
        session.commit()
    return queued


def run_forever() -> None:
    poll_interval_s = settings.scheduler_poll_interval_s
    logger.info("Cronflow scheduler started with poll interval %s", poll_interval_s)
    while True:
        try:
            queued = enqueue_due_jobs()
            logger.info("Scheduler cycle complete queued=%s", queued)
        except Exception:
            logger.exception("Scheduler cycle failed")
        time.sleep(poll_interval_s)


if __name__ == "__main__":
    run_forever()
