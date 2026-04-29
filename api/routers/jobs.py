from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.database import SessionLocal, get_db_session
from api.metrics import build_metrics_payload
from api.schemas import HealthResponse, JobCreate, JobResponse, JobRunResponse, JobUpdate, TriggerResponse
from api.services.jobs import create_job, enqueue_job, get_job_or_404, list_job_runs, list_jobs, soft_delete_job, update_job
from cronflow.redis_client import get_redis_client


router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])
health_router = APIRouter(tags=["system"])


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job_endpoint(payload: JobCreate, session: Session = Depends(get_db_session)) -> JobResponse:
    job = create_job(session, payload)
    return JobResponse.model_validate(job)


@router.get("", response_model=list[JobResponse])
def list_jobs_endpoint(session: Session = Depends(get_db_session)) -> list[JobResponse]:
    return [JobResponse.model_validate(job) for job in list_jobs(session)]


@router.get("/{job_id}", response_model=JobResponse)
def get_job_endpoint(job_id: str, session: Session = Depends(get_db_session)) -> JobResponse:
    return JobResponse.model_validate(get_job_or_404(session, job_id))


@router.put("/{job_id}", response_model=JobResponse)
def update_job_endpoint(job_id: str, payload: JobUpdate, session: Session = Depends(get_db_session)) -> JobResponse:
    job = get_job_or_404(session, job_id)
    updated = update_job(session, job, payload)
    return JobResponse.model_validate(updated)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job_endpoint(job_id: str, session: Session = Depends(get_db_session)) -> Response:
    job = get_job_or_404(session, job_id)
    soft_delete_job(session, job)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{job_id}/trigger", response_model=TriggerResponse, status_code=status.HTTP_202_ACCEPTED)
def trigger_job_endpoint(job_id: str, session: Session = Depends(get_db_session)) -> TriggerResponse:
    job = get_job_or_404(session, job_id)
    enqueue_job(get_redis_client(), job, "manual")
    return TriggerResponse(message="Job queued", job_id=job.id)


@router.get("/{job_id}/runs", response_model=list[JobRunResponse])
def list_job_runs_endpoint(job_id: str, session: Session = Depends(get_db_session)) -> list[JobRunResponse]:
    get_job_or_404(session, job_id)
    return [JobRunResponse.model_validate(run) for run in list_job_runs(session, job_id)]


@health_router.get("/health", response_model=HealthResponse)
def healthcheck(session: Session = Depends(get_db_session)) -> HealthResponse:
    database_status = "ok"
    redis_status = "ok"
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        database_status = "error"
    try:
        get_redis_client().ping()
    except Exception:
        redis_status = "error"
    overall = "ok" if database_status == "ok" and redis_status == "ok" else "degraded"
    return HealthResponse(status=overall, database=database_status, redis=redis_status)


@health_router.get("/metrics")
def metrics_endpoint() -> Response:
    payload, content_type = build_metrics_payload(SessionLocal)
    return Response(content=payload, media_type=content_type)
