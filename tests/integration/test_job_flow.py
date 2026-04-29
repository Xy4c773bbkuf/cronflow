from api.models import JobLog, JobRun
from worker.main import process_next_job


def test_create_trigger_and_process_job(client, db_session, fake_redis, monkeypatch):
    monkeypatch.setattr(
        "worker.main.upload_logs_to_s3",
        lambda job, job_run, job_log: ("cronflow-test-logs", f"job-runs/{job.id}/{job_run.id}.log"),
    )

    create_response = client.post(
        "/api/v1/jobs",
        json={
            "name": "integration-job",
            "command": "echo integration-pass",
            "cron_expression": "*/5 * * * *",
            "is_active": True,
            "max_retries": 1,
            "retry_delay_s": 1,
            "timeout_s": 30,
        },
    )
    job_id = create_response.json()["id"]

    trigger_response = client.post(f"/api/v1/jobs/{job_id}/trigger")

    assert trigger_response.status_code == 202
    assert process_next_job(timeout_s=1) is True

    runs = db_session.query(JobRun).filter(JobRun.job_id == job_id).all()
    assert len(runs) == 1
    assert runs[0].status == "SUCCESS"

    logs = db_session.query(JobLog).filter(JobLog.job_run_id == runs[0].id).all()
    assert len(logs) == 1
    assert "integration-pass" in (logs[0].stdout or "")
