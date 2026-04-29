# Cronflow

Cronflow is a distributed cron job scheduler that lets users create shell-command jobs over an HTTP API, evaluates cron schedules on a polling loop, pushes due work into Redis, executes jobs with worker processes, stores run history in PostgreSQL, archives logs in S3, and exposes operational metrics for monitoring.

This README is written as both:

- a project guide
- a report-ready explanation of the system from beginning to end

## Master Prompt

Use this prompt when you want a complete explanation of Cronflow for reporting, viva, presentation, documentation, or self-study:

```text
Explain the Cronflow project from beginning to end in very simple words but with full technical accuracy. Cover the goal of the project, the problem it solves, the meaning of distributed cron scheduling, the role of every folder, the role of every service, the database design, the API flow, the scheduler flow, the Redis queue flow, the worker execution flow, retry behavior, log storage in PostgreSQL and S3, Prometheus metrics, Docker setup, frontend behavior, Kubernetes files, Terraform files, Jenkins pipeline, test strategy, local development flow, EC2 deployment flow, and the exact end-to-end lifecycle of a job from creation to execution to log archival. Also explain why each technology was chosen, what happens on success and failure, and how all parts communicate with each other. Keep the language beginner-friendly, but do not skip implementation details.
```

## 1. Project Goal

The goal of Cronflow is to run shell commands on schedules in a reliable, observable, and scalable way.

Instead of logging into a machine and manually setting many cron entries, Cronflow gives you:

- an API to create jobs
- a dashboard to manage jobs
- a scheduler to detect when jobs are due
- a queue to pass work safely
- workers to execute commands
- a database to store history
- object storage to keep logs
- metrics to monitor the system

In one sentence:

Cronflow is a backend system that turns scheduled commands into managed workloads.

## 2. Problem It Solves

Traditional machine cron has limits:

- schedules are tied to one machine
- there is no central API
- no shared job history
- no built-in retries
- no structured logs
- no simple dashboard
- poor visibility into failures

Cronflow solves that by separating scheduling, queueing, execution, storage, and monitoring into dedicated services.

## 3. What “Distributed Cron Scheduler” Means

“Distributed” means the system is split into separate components that work together instead of one giant process doing everything.

In Cronflow:

- the API accepts job definitions
- the scheduler checks timing
- Redis carries work messages
- the worker executes commands
- PostgreSQL stores state
- S3 stores log files
- Prometheus scrapes metrics
- the frontend displays the control panel

This design makes the system easier to scale and easier to reason about.

## 4. High-Level Architecture

Main runtime services:

- `frontend`
- `api`
- `scheduler`
- `worker`
- `postgres`
- `redis`
- `prometheus`
- `grafana`

Optional local-only service:

- `minio`

Flow summary:

1. User creates a job through the frontend or API.
2. API validates the cron expression and stores the job in PostgreSQL.
3. Scheduler polls the database every 30 seconds.
4. If a job is due, scheduler pushes a message into Redis.
5. Worker blocks on Redis with `BLPOP`.
6. Worker executes the command using `subprocess.run(shell=True)`.
7. Worker stores run results in PostgreSQL.
8. Worker stores logs in PostgreSQL first.
9. Worker uploads the same log payload to S3.
10. Prometheus scrapes `/metrics`.
11. Users inspect state through the API or frontend.

## 5. Folder-by-Folder Explanation

### `api/`

Contains the FastAPI application.

Important files:

- `api/main.py`: starts the API app and CORS middleware
- `api/routers/jobs.py`: HTTP endpoints
- `api/schemas.py`: request and response validation
- `api/models.py`: SQLAlchemy ORM models
- `api/services/jobs.py`: reusable job operations
- `api/metrics.py`: custom Prometheus collector
- `api/requirements.txt`: Python dependencies
- `api/Dockerfile`: API image definition

### `cronflow/`

Shared core package used by multiple services.

Important files:

- `config.py`: environment-based settings
- `database.py`: SQLAlchemy engine and session factory
- `redis_client.py`: Redis connection helper
- `s3.py`: boto3 S3 client creation
- `logging.py`: common logging setup

### `scheduler/`

Contains the scheduler process.

Important files:

- `scheduler/main.py`: polling loop and due-job enqueue logic
- `scheduler/Dockerfile`: scheduler container build

### `worker/`

Contains the worker process.

Important files:

- `worker/main.py`: Redis consumption, subprocess execution, retries, DB logging, S3 uploads
- `worker/Dockerfile`: worker container build

### `migrations/`

Alembic migration files.

Important files:

- `migrations/env.py`: Alembic environment setup
- `migrations/versions/0001_initial.py`: initial schema creation

### `tests/`

Test suite for unit, integration, and load testing.

Important files:

- `tests/unit/test_cron_validation.py`
- `tests/unit/test_api.py`
- `tests/integration/test_job_flow.py`
- `tests/load/locustfile.py`
- `tests/conftest.py`

### `monitoring/`

Monitoring configuration.

Important files:

- `monitoring/prometheus.yml`
- `monitoring/grafana/datasources.yml`

### `infra/terraform/`

Cloud infrastructure definitions.

Important files:

- `main.tf`
- `variables.tf`
- `outputs.tf`
- `versions.tf`

### `infra/k8s/`

Kubernetes manifests.

Important files:

- `namespace.yaml`
- `configmap.yaml`
- `secret.yaml`
- `api-deployment.yaml`
- `scheduler-deployment.yaml`
- `worker-deployment.yaml`
- `service.yaml`
- `keda-worker-scaledobject.yaml`

### `jenkins/`

Contains CI/CD pipeline configuration.

Important file:

- `jenkins/Jenkinsfile`

### Root files

- `docker-compose.yml`: local runtime stack
- `docker-compose.ec2.yml`: EC2-specific override
- `docker-compose.test.yml`: test runtime stack
- `alembic.ini`: migration config
- `pytest.ini`: test config
- `.env.example`: sample environment variables
- `.gitignore`: prevents secrets and caches from being committed

## 6. Technology Choices and Why They Were Used

### Python 3.11

Chosen because it is modern, widely supported, and fits web, worker, and scripting workloads well.

### FastAPI

Chosen for:

- fast API development
- request validation
- automatic HTTP structure
- strong Python typing support

### SQLAlchemy 2.x

Chosen for:

- structured database models
- session handling
- maintainable DB access

### PostgreSQL

Chosen because it is reliable for relational data like:

- jobs
- runs
- logs
- timestamps
- foreign keys

### Redis

Chosen because it is fast and simple for queue behavior.

Used for:

- `LPUSH` when scheduling or manual triggering
- `BLPOP` when workers consume jobs

### croniter

Chosen to validate cron expressions and calculate schedule points.

### boto3

Chosen to upload log files to S3-compatible storage or real AWS S3.

### Prometheus client

Chosen to expose `/metrics` in a format that Prometheus can scrape.

### Docker

Chosen to package all services consistently.

### Kubernetes

Chosen to describe production-style orchestration.

### Terraform

Chosen to define cloud infrastructure as code.

### Jenkins

Chosen to define a CI/CD pipeline for testing, building, pushing, and deployment.

### pytest

Chosen because it is standard and simple for unit and integration testing.

## 7. Environment Variables

Cronflow uses environment variables for all config.

Important variables:

- `DATABASE_URL`
- `REDIS_URL`
- `REDIS_QUEUE_NAME`
- `S3_BUCKET`
- `S3_ENDPOINT_URL`
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `SCHEDULER_POLL_INTERVAL_S`
- `WORKER_SLEEP_S`
- `LOG_LEVEL`

This makes the app portable across:

- local Docker
- EC2
- Kubernetes

## 8. Database Design

Cronflow uses three main tables.

### `jobs`

Stores the job definition itself.

Important columns:

- `id`
- `name`
- `command`
- `cron_expression`
- `is_active`
- `max_retries`
- `retry_delay_s`
- `timeout_s`
- `last_scheduled_at`
- `deleted_at`
- `created_at`
- `updated_at`

Meaning:

- `last_scheduled_at` helps prevent duplicate scheduling
- `deleted_at` enables soft delete
- timestamps use timezone-aware columns

### `job_runs`

Stores each execution attempt.

Important columns:

- `id`
- `job_id`
- `status`
- `trigger_type`
- `attempt`
- `exit_code`
- `duration_s`
- `started_at`
- `finished_at`
- `created_at`
- `updated_at`

Possible statuses:

- `RUNNING`
- `SUCCESS`
- `FAILED`
- `TIMED_OUT`

### `job_logs`

Stores output and archive references.

Important columns:

- `id`
- `job_run_id`
- `stdout`
- `stderr`
- `s3_bucket`
- `s3_key`
- `created_at`

This satisfies the project rule:

- logs are stored in DB first
- then uploaded to S3

## 9. API Endpoints

The API provides the following routes.

### `POST /api/v1/jobs`

Creates a job.

What happens:

1. FastAPI receives JSON.
2. Pydantic validates input.
3. `croniter` validates cron expression.
4. SQLAlchemy creates a `jobs` row.
5. Job is returned to the caller.

### `GET /api/v1/jobs`

Lists jobs that are not soft deleted.

### `GET /api/v1/jobs/{id}`

Returns a single job by ID.

### `PUT /api/v1/jobs/{id}`

Updates mutable fields like:

- command
- cron expression
- retry values
- timeout
- active flag

### `DELETE /api/v1/jobs/{id}`

Soft deletes the job.

What happens:

- `deleted_at` gets set
- `is_active` becomes `False`
- job history remains preserved

### `POST /api/v1/jobs/{id}/trigger`

Manually queues a job immediately.

What happens:

- API finds the job
- pushes a Redis message with `LPUSH`
- returns `202 Accepted`

### `GET /api/v1/jobs/{id}/runs`

Returns run history for one job.

### `GET /health`

Checks:

- database connectivity
- Redis connectivity

### `GET /metrics`

Exposes Prometheus metrics.

## 10. Cron Validation

Cronflow validates cron expressions using `croniter`.

Examples:

- `*/5 * * * *` means every 5 minutes
- `0 2 * * *` means every day at 2 AM

If the cron is invalid, the API returns `422`.

This prevents bad schedules from entering the system.

## 11. Scheduler Logic

The scheduler runs in a loop.

Polling interval:

- every 30 seconds by default

Core job of the scheduler:

- check whether any active, non-deleted job is due

Important logic:

1. Load all active jobs.
2. For each job, calculate the previous cron tick using `croniter`.
3. Compare it to current time.
4. Use:

```text
is_due = (now - last_cron_tick) <= POLL_INTERVAL
```

5. Ensure the same schedule tick was not already processed using `last_scheduled_at`.
6. If due, push a message into Redis.
7. Update `last_scheduled_at`.

Why this matters:

- scheduler does not run commands itself
- it only decides whether work is due
- Redis becomes the handoff point

## 12. Redis Queue Behavior

Redis is used like a work inbox.

When a job is due or manually triggered:

- the producer uses `LPUSH`

When a worker is waiting:

- the consumer uses `BLPOP`

Why `BLPOP`:

- it blocks and waits for work
- avoids busy-wait loops
- is simple for one-queue job processing

Queue payload contains values like:

- `job_id`
- `trigger_type`
- `attempt`
- enqueue timestamp

## 13. Worker Execution Lifecycle

This is the most important runtime path.

When the worker gets a Redis message:

1. Parse the payload.
2. Look up the job in PostgreSQL.
3. Skip if the job is deleted or missing.
4. Create a `job_runs` record with `RUNNING`.
5. Execute the job command with:

```python
subprocess.run(shell=True)
```

6. Capture:
   - `stdout`
   - `stderr`
   - exit code
   - duration
7. Decide final status:
   - `SUCCESS` when return code is `0`
   - `FAILED` when return code is non-zero
   - `TIMED_OUT` when timeout is hit
8. Update the `job_runs` row.
9. Create the `job_logs` row in PostgreSQL.
10. Upload a formatted log file to S3.
11. Save `s3_bucket` and `s3_key`.
12. If retry conditions are met, sleep and requeue.

## 14. Retry Logic

Retry happens only when:

- status is `FAILED` or `TIMED_OUT`
- `attempt < max_retries`

Process:

1. Worker checks current attempt.
2. If retry allowed, worker waits `retry_delay_s`.
3. Worker pushes the job back into Redis.
4. Trigger type becomes `retry`.

This makes transient failures recover automatically.

## 15. Logging Strategy

Cronflow follows a two-stage logging rule.

### Stage 1: store in PostgreSQL

Worker inserts a `job_logs` record containing:

- `stdout`
- `stderr`

### Stage 2: upload to S3

Then the worker creates a log file body like:

- job id
- run id
- status
- stdout section
- stderr section

That payload is uploaded to S3.

Why both DB and S3:

- DB is great for structured query and linking logs to runs
- S3 is better for longer-term object storage

## 16. Metrics

Prometheus metrics exposed:

- `cronflow_jobs_created_total`
- `cronflow_job_runs_total{status}`
- `cronflow_queue_length`
- `cronflow_job_duration_seconds`
- `cronflow_jobs_active_total`

Meaning:

### `cronflow_jobs_created_total`

Total number of jobs stored.

### `cronflow_job_runs_total{status}`

Number of runs grouped by status.

### `cronflow_queue_length`

Current Redis queue length.

### `cronflow_job_duration_seconds`

Histogram-style duration metric for run times.

### `cronflow_jobs_active_total`

Number of active jobs that are not deleted.

These metrics help answer:

- Are jobs being created?
- Are jobs succeeding or failing?
- Is the queue growing?
- Are runtimes increasing?
- How many jobs are active?

## 17. Frontend

The frontend is a lightweight static dashboard served by nginx.

It provides:

- API health display
- job creation form
- job list
- trigger buttons
- delete buttons
- run history display

Important frontend behavior:

- same-origin API calls
- reverse proxy through nginx
- API routes proxied to the backend container

On EC2, the frontend becomes the public entrypoint.

## 18. Docker Design

Each core Python service has its own Dockerfile:

- `api/Dockerfile`
- `scheduler/Dockerfile`
- `worker/Dockerfile`

The local compose stack includes:

- postgres
- redis
- api
- scheduler
- worker
- prometheus
- grafana
- frontend
- minio

MinIO exists for local S3-compatible testing.

When using real AWS S3:

- `S3_ENDPOINT_URL` is left empty
- worker talks to AWS directly through boto3

## 19. Local Development Flow

Typical local run:

```bash
docker compose up --build
```

Then use:

- frontend: `http://localhost:8080`
- health: `http://localhost:8000/health`
- metrics: `http://localhost:8000/metrics`

Local development purpose:

- run everything on one machine
- test API, scheduling, queueing, execution, metrics, and S3-compatible uploads

## 20. EC2 Deployment Flow

The EC2 path uses:

- `docker-compose.yml`
- `docker-compose.ec2.yml`

The EC2 override:

- keeps frontend as the public entrypoint
- maps frontend to port `80`
- allows same-origin browser access

Typical EC2 startup:

```bash
docker compose -f docker-compose.yml -f docker-compose.ec2.yml up --build -d
```

Then access:

- `http://<ec2-public-ip>/`

## 21. Kubernetes Design

Kubernetes files describe how Cronflow would run in a cluster.

Included resources:

- namespace
- configmap
- secret
- api deployment
- scheduler deployment
- worker deployment
- service
- KEDA ScaledObject

### Why KEDA for workers

Workers are queue consumers.

KEDA lets the system scale workers based on queue pressure.

That means:

- small workload -> fewer workers
- big queue -> more workers

## 22. Terraform Design

Terraform files provision:

- VPC
- public and private subnets
- internet gateway
- EKS cluster
- RDS PostgreSQL
- ElastiCache Redis
- S3 bucket
- IAM role for S3 access

This shows how Cronflow could be deployed with managed AWS services instead of local containers for every dependency.

## 23. Jenkins Pipeline

Jenkins stages:

1. Checkout
2. Test
3. Build images
4. Push images to ECR
5. Deploy to Kubernetes

Why this matters:

- code changes can be validated automatically
- image builds become repeatable
- deployment becomes standardized

## 24. Test Strategy

Cronflow includes multiple testing layers.

### Unit tests

Used for:

- cron validation
- API behavior

### Integration test

Used for:

- create job
- trigger job
- process queue item
- verify run record
- verify log record

### Load test

Locust file simulates repeated job creation and listing behavior.

This gives:

- correctness testing
- workflow testing
- basic performance simulation

## 25. End-to-End Story of One Job

This section is the full life cycle in plain language.

Imagine a user creates this job:

- name: `backup-job`
- command: `echo backup finished`
- cron: `*/5 * * * *`

Here is exactly what happens.

### Step 1: user sends job to API

The frontend or client sends JSON to:

```text
POST /api/v1/jobs
```

### Step 2: API validates input

FastAPI and Pydantic check:

- required fields exist
- integer values are valid
- cron is valid using `croniter`

### Step 3: job is stored in PostgreSQL

A new row is inserted into `jobs`.

### Step 4: scheduler wakes up

Every 30 seconds, the scheduler reads active jobs from PostgreSQL.

### Step 5: scheduler checks if job is due

It calculates the most recent cron tick and compares it to now.

If the job is due and not already scheduled for that tick:

- it pushes a Redis message

### Step 6: Redis holds the work

The job waits in the queue.

### Step 7: worker receives the job

Worker is blocked on `BLPOP`, so it wakes as soon as a message arrives.

### Step 8: worker creates run record

It inserts a row in `job_runs` with:

- `RUNNING`
- trigger type
- attempt number

### Step 9: worker executes command

It runs:

```text
echo backup finished
```

using `subprocess.run(shell=True)`.

### Step 10: worker captures output

It stores:

- stdout
- stderr
- exit code
- duration

### Step 11: worker finalizes run status

If exit code is `0`:

- status becomes `SUCCESS`

If command fails:

- status becomes `FAILED`

If timeout happens:

- status becomes `TIMED_OUT`

### Step 12: worker stores logs in DB

It inserts a `job_logs` record.

### Step 13: worker uploads log file to S3

It uploads a text object like:

```text
job_id=...
job_run_id=...
status=SUCCESS
[stdout]
backup finished

[stderr]
```

### Step 14: worker stores S3 reference

It updates the log row with:

- bucket name
- object key

### Step 15: user checks history

The user can call:

```text
GET /api/v1/jobs/{id}/runs
```

or view it in the frontend.

### Step 16: Prometheus sees it

Metrics now reflect:

- higher run count
- possible duration histogram changes

That is the full journey.

## 26. Success and Failure Paths

### Success path

- job is due
- queued successfully
- worker executes command
- exit code `0`
- run marked `SUCCESS`
- log saved in DB
- log uploaded to S3

### Failure path

- command exits non-zero
- run marked `FAILED`
- stdout and stderr still stored
- log uploaded to S3
- retry may happen if allowed

### Timeout path

- subprocess hits timeout
- run marked `TIMED_OUT`
- retry may happen if allowed

## 27. Security and Operational Notes

Important operational practices:

- never commit `.env`
- rotate AWS secrets if exposed
- avoid exposing DB and Redis publicly
- prefer frontend as public entrypoint on EC2
- store secrets in environment variables or secret managers

## 28. Useful Commands

### Local startup

```bash
docker compose up --build
```

### Local tests

```bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from tests
```

### EC2 startup

```bash
docker compose -f docker-compose.yml -f docker-compose.ec2.yml up --build -d
```

### Health check

```bash
curl http://localhost/health
```

### Create a sample job

```bash
curl -X POST http://localhost/api/v1/jobs \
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

## 29. Final Summary

Cronflow is a production-style distributed scheduler that:

- accepts jobs over HTTP
- stores them in PostgreSQL
- checks schedules every 30 seconds
- queues work in Redis
- executes commands with worker processes
- keeps run history
- stores logs in DB and S3
- exposes monitoring metrics
- supports Docker, EC2, Kubernetes, Terraform, Jenkins, and tests

If you need one line for a report:

Cronflow is a centralized, distributed cron job management system that combines API-driven job creation, queue-based execution, persistent run tracking, object-storage log archival, and production-oriented deployment tooling.
