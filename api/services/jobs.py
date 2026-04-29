from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.models import Job, JobRun
from api.schemas import JobCreate, JobUpdate
from cronflow.config import settings


def list_jobs(session: Session) -> list[Job]:
    statement = select(Job).where(Job.deleted_at.is_(None)).order_by(Job.created_at.desc())
    return list(session.scalars(statement).all())


def get_job_or_404(session: Session, job_id: str) -> Job:
    job = session.get(Job, job_id)
    if job is None or job.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


def create_job(session: Session, payload: JobCreate) -> Job:
    job = Job(**payload.model_dump())
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def update_job(session: Session, job: Job, payload: JobUpdate) -> Job:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, field, value)
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def soft_delete_job(session: Session, job: Job) -> None:
    job.deleted_at = datetime.now(timezone.utc)
    job.is_active = False
    session.add(job)
    session.commit()


def enqueue_job(redis_client, job: Job, trigger_type: str, attempt: int = 0) -> None:
    message = json.dumps(
        {
            "job_id": job.id,
            "trigger_type": trigger_type,
            "attempt": attempt,
            "enqueued_at": datetime.now(timezone.utc).isoformat(),
            "queue": settings.redis_queue_name,
        }
    )
    redis_client.lpush(settings.redis_queue_name, message)


def list_job_runs(session: Session, job_id: str) -> list[JobRun]:
    statement = select(JobRun).where(JobRun.job_id == job_id).order_by(JobRun.created_at.desc())
    return list(session.scalars(statement).all())
