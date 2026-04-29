from api.schemas import JobCreate, JobUpdate
import pytest
from pydantic import ValidationError


def test_valid_cron_expression_is_accepted():
    payload = JobCreate(
        name="nightly-job",
        command="echo ok",
        cron_expression="*/5 * * * *",
        is_active=True,
        max_retries=2,
        retry_delay_s=10,
        timeout_s=60,
    )
    assert payload.cron_expression == "*/5 * * * *"


def test_invalid_cron_expression_raises_validation_error():
    with pytest.raises(ValidationError):
        JobCreate(
            name="broken-job",
            command="echo fail",
            cron_expression="not-a-cron",
            is_active=True,
            max_retries=2,
            retry_delay_s=10,
            timeout_s=60,
        )


def test_job_update_rejects_invalid_cron_expression():
    with pytest.raises(ValidationError):
        JobUpdate(cron_expression="bad cron")
