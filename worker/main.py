from __future__ import annotations

import json
import logging
import subprocess
import time
from datetime import datetime, timezone

from botocore.exceptions import BotoCoreError, ClientError

from api.models import Job, JobLog, JobRun
from cronflow.config import settings
from cronflow.database import SessionLocal
from cronflow.logging import configure_logging
from cronflow.redis_client import get_redis_client
from cronflow.s3 import get_s3_client


configure_logging()
logger = logging.getLogger("cronflow.worker")


def upload_logs_to_s3(job: Job, job_run: JobRun, job_log: JobLog) -> tuple[str | None, str | None]:
    payload = "\n".join(
        [
            f"job_id={job.id}",
            f"job_run_id={job_run.id}",
            f"status={job_run.status}",
            "[stdout]",
            job_log.stdout or "",
            "[stderr]",
            job_log.stderr or "",
        ]
    )
    s3_key = f"job-runs/{job.id}/{job_run.id}.log"
    client = get_s3_client()
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except Exception:
        client.create_bucket(Bucket=settings.s3_bucket)
    client.put_object(Bucket=settings.s3_bucket, Key=s3_key, Body=payload.encode("utf-8"))
    return settings.s3_bucket, s3_key


def requeue_job(redis_client, payload: dict, job: Job) -> None:
    next_attempt = int(payload.get("attempt", 0)) + 1
    retry_payload = payload | {"attempt": next_attempt, "trigger_type": "retry"}
    time.sleep(job.retry_delay_s)
    redis_client.lpush(settings.redis_queue_name, json.dumps(retry_payload))


def execute_job(payload: dict) -> None:
    redis_client = get_redis_client()
    job_id = payload["job_id"]
    attempt = int(payload.get("attempt", 0))
    trigger_type = payload.get("trigger_type", "manual")
    now = datetime.now(timezone.utc)

    with SessionLocal() as session:
        job = session.get(Job, job_id)
        if job is None or job.deleted_at is not None:
            logger.warning("Skipping missing or deleted job_id=%s", job_id)
            return

        job_run = JobRun(
            job_id=job.id,
            status="RUNNING",
            trigger_type=trigger_type,
            attempt=attempt,
            started_at=now,
        )
        session.add(job_run)
        session.commit()
        session.refresh(job_run)

        stdout = ""
        stderr = ""
        exit_code = None
        status_value = "SUCCESS"
        started_at = now
        finished_at = now

        try:
            result = subprocess.run(
                job.command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=job.timeout_s,
                check=False,
            )
            stdout = result.stdout
            stderr = result.stderr
            exit_code = result.returncode
            status_value = "SUCCESS" if result.returncode == 0 else "FAILED"
            finished_at = datetime.now(timezone.utc)
        except subprocess.TimeoutExpired as exc:
            stdout = exc.stdout or ""
            stderr = exc.stderr or "Command timed out"
            exit_code = None
            status_value = "TIMED_OUT"
            finished_at = datetime.now(timezone.utc)
        except Exception as exc:
            stderr = str(exc)
            status_value = "FAILED"
            finished_at = datetime.now(timezone.utc)

        job_run.status = status_value
        job_run.exit_code = exit_code
        job_run.finished_at = finished_at
        job_run.duration_s = max((finished_at - started_at).total_seconds(), 0.0)
        session.add(job_run)
        session.commit()

        job_log = JobLog(
            job_run_id=job_run.id,
            stdout=stdout,
            stderr=stderr,
        )
        session.add(job_log)
        session.commit()
        session.refresh(job_log)

        try:
            bucket, s3_key = upload_logs_to_s3(job, job_run, job_log)
            job_log.s3_bucket = bucket
            job_log.s3_key = s3_key
            session.add(job_log)
            session.commit()
        except (BotoCoreError, ClientError, Exception):
            logger.exception("Failed to upload logs to S3 for job_run_id=%s", job_run.id)
            session.rollback()

        should_retry = status_value in {"FAILED", "TIMED_OUT"} and attempt < job.max_retries
        if should_retry:
            logger.info("Retrying job_id=%s attempt=%s", job.id, attempt + 1)
            requeue_job(redis_client, payload, job)


def process_next_job(timeout_s: int = 5) -> bool:
    redis_client = get_redis_client()
    item = redis_client.blpop(settings.redis_queue_name, timeout=timeout_s)
    if not item:
        return False
    _, message = item
    payload = json.loads(message)
    execute_job(payload)
    return True


def run_forever() -> None:
    logger.info("Cronflow worker started")
    while True:
        try:
            processed = process_next_job(timeout_s=settings.worker_sleep_s)
            if not processed:
                time.sleep(1)
        except Exception:
            logger.exception("Worker loop failure")
            time.sleep(5)


if __name__ == "__main__":
    run_forever()
