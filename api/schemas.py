from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from croniter import croniter


class JobBase(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    command: str = Field(min_length=1)
    cron_expression: str = Field(min_length=1, max_length=255)
    is_active: bool = True
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_delay_s: int = Field(default=30, ge=1, le=3600)
    timeout_s: int = Field(default=300, ge=1, le=86400)

    @field_validator("cron_expression")
    @classmethod
    def validate_cron_expression(cls, value: str) -> str:
        if not croniter.is_valid(value):
            raise ValueError("Invalid cron expression")
        return value


class JobCreate(JobBase):
    pass


class JobUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    command: str | None = Field(default=None, min_length=1)
    cron_expression: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool | None = None
    max_retries: int | None = Field(default=None, ge=0, le=10)
    retry_delay_s: int | None = Field(default=None, ge=1, le=3600)
    timeout_s: int | None = Field(default=None, ge=1, le=86400)

    @field_validator("cron_expression")
    @classmethod
    def validate_optional_cron_expression(cls, value: str | None) -> str | None:
        if value is not None and not croniter.is_valid(value):
            raise ValueError("Invalid cron expression")
        return value


class JobResponse(JobBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    deleted_at: datetime | None
    last_scheduled_at: datetime | None
    created_at: datetime
    updated_at: datetime


class JobRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    status: str
    trigger_type: str
    attempt: int
    exit_code: int | None
    duration_s: float | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TriggerResponse(BaseModel):
    message: str
    job_id: str


class HealthResponse(BaseModel):
    status: str
    database: str
    redis: str
