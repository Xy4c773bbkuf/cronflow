from locust import HttpUser, between, task


class CronflowUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def create_and_list_jobs(self):
        self.client.post(
            "/api/v1/jobs",
            json={
                "name": "locust-job",
                "command": "echo locust",
                "cron_expression": "*/10 * * * *",
                "is_active": True,
                "max_retries": 1,
                "retry_delay_s": 5,
                "timeout_s": 30,
            },
        )
        self.client.get("/api/v1/jobs")
