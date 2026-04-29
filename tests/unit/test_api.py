def test_create_job_returns_201(client):
    response = client.post(
        "/api/v1/jobs",
        json={
            "name": "echo-job",
            "command": "echo hello",
            "cron_expression": "*/5 * * * *",
            "is_active": True,
            "max_retries": 1,
            "retry_delay_s": 5,
            "timeout_s": 30,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "echo-job"
    assert body["cron_expression"] == "*/5 * * * *"


def test_create_job_with_invalid_cron_returns_422(client):
    response = client.post(
        "/api/v1/jobs",
        json={
            "name": "invalid-job",
            "command": "echo hello",
            "cron_expression": "bad cron",
            "is_active": True,
            "max_retries": 1,
            "retry_delay_s": 5,
            "timeout_s": 30,
        },
    )

    assert response.status_code == 422


def test_trigger_job_pushes_redis_message(client, fake_redis):
    create_response = client.post(
        "/api/v1/jobs",
        json={
            "name": "manual-job",
            "command": "echo hello",
            "cron_expression": "*/5 * * * *",
            "is_active": True,
            "max_retries": 1,
            "retry_delay_s": 5,
            "timeout_s": 30,
        },
    )
    job_id = create_response.json()["id"]

    response = client.post(f"/api/v1/jobs/{job_id}/trigger")

    assert response.status_code == 202
    assert fake_redis.llen("cronflow:test:jobs") == 1
