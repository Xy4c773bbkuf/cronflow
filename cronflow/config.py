from __future__ import annotations

import os
from dataclasses import dataclass


def _get_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    return int(value)


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "cronflow")
    env: str = os.getenv("APP_ENV", "development")
    api_host: str = os.getenv("API_HOST", "0.0.0.0")
    api_port: int = _get_int("API_PORT", 8000)
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://cronflow:cronflow@postgres:5432/cronflow",
    )
    redis_url: str = os.getenv("REDIS_URL", "redis://redis:6379/0")
    redis_queue_name: str = os.getenv("REDIS_QUEUE_NAME", "cronflow:jobs")
    scheduler_poll_interval_s: int = _get_int("SCHEDULER_POLL_INTERVAL_S", 30)
    worker_sleep_s: int = _get_int("WORKER_SLEEP_S", 5)
    aws_region: str = os.getenv("AWS_REGION", "us-east-1")
    s3_bucket: str = os.getenv("S3_BUCKET", "cronflow-logs")
    s3_endpoint_url: str | None = os.getenv("S3_ENDPOINT_URL")
    aws_access_key_id: str | None = os.getenv("AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str | None = os.getenv("AWS_SECRET_ACCESS_KEY")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    metrics_enabled: bool = _get_bool("METRICS_ENABLED", True)
    default_job_timeout_s: int = _get_int("DEFAULT_JOB_TIMEOUT_S", 300)
    default_job_max_retries: int = _get_int("DEFAULT_JOB_MAX_RETRIES", 3)
    default_job_retry_delay_s: int = _get_int("DEFAULT_JOB_RETRY_DELAY_S", 30)


settings = Settings()
