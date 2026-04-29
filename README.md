# Cronflow

Cronflow is a distributed cron job scheduler built with FastAPI, SQLAlchemy, PostgreSQL, Redis, croniter, boto3, Prometheus, Docker, Kubernetes, Jenkins, Terraform, pytest, and a lightweight operations dashboard.

## Services

- `api`: CRUD and trigger APIs for jobs plus health and Prometheus metrics endpoints.
- `scheduler`: polls the database every 30 seconds and enqueues due jobs into Redis.
- `worker`: consumes Redis jobs, runs commands with `subprocess.run(shell=True)`, stores logs in PostgreSQL, then uploads them to S3.
- `frontend`: static dashboard for creating jobs, triggering runs, and inspecting health.

## Local Run

```bash
docker compose up --build
```

API:

- `http://localhost:8000/api/v1/jobs`
- `http://localhost:8000/health`
- `http://localhost:8000/metrics`

Frontend:

- `http://localhost:8080`

Monitoring:

- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000`

## EC2 Deploy

Use the frontend container as the public entrypoint on port `80`. It serves the UI and reverse proxies `/api`, `/health`, and `/metrics` to the internal API container.

1. Launch an Ubuntu EC2 instance.
2. Open security group ingress:
   - `80/tcp` from your users
   - `22/tcp` from your IP
   - optional `3000/tcp`, `9090/tcp`, `5432/tcp`, `6379/tcp` only if you explicitly want remote access
3. Install Docker and Docker Compose plugin on the instance.
4. Copy this repo to the instance.
5. Create `.env` on the instance with production values.
6. Run:

```bash
docker compose -f docker-compose.yml -f docker-compose.ec2.yml up --build -d
```

Then access the app at:

- `http://<your-ec2-public-ip>/`

Useful EC2 commands:

```bash
docker compose -f docker-compose.yml -f docker-compose.ec2.yml ps
docker compose -f docker-compose.yml -f docker-compose.ec2.yml logs -f
docker compose -f docker-compose.yml -f docker-compose.ec2.yml up --build -d
```

## Tests

```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
```

## Example Job

```bash
curl -X POST http://localhost:8000/api/v1/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "name": "echo-hello",
    "command": "echo hello cronflow",
    "cron_expression": "*/5 * * * *",
    "is_active": true,
    "max_retries": 2,
    "retry_delay_s": 5,
    "timeout_s": 60
  }'
```

## Terraform

Infrastructure code is in `infra/terraform` and provisions:

- VPC
- EKS
- RDS PostgreSQL
- ElastiCache Redis
- S3 bucket
- IAM role for S3 access

## Kubernetes

Kubernetes manifests are in `infra/k8s` and include:

- namespace
- configmap
- secrets
- api deployment
- scheduler deployment
- worker deployment
- service
- KEDA ScaledObject for worker autoscaling
