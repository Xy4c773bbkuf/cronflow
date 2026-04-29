from __future__ import annotations

from collections.abc import Iterable

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, generate_latest
from prometheus_client.core import CounterMetricFamily, GaugeMetricFamily, HistogramMetricFamily
from sqlalchemy import func, select

from api.models import Job, JobRun
from cronflow.config import settings
from cronflow.redis_client import get_redis_client


class CronflowCollector:
    def __init__(self, session_factory):
        self.session_factory = session_factory

    def collect(self) -> Iterable:
        with self.session_factory() as session:
            total_jobs = session.scalar(select(func.count(Job.id))) or 0
            active_jobs = session.scalar(
                select(func.count(Job.id)).where(Job.is_active.is_(True), Job.deleted_at.is_(None))
            ) or 0
            run_counts = session.execute(
                select(JobRun.status, func.count(JobRun.id)).group_by(JobRun.status)
            ).all()
            durations = [value for value in session.scalars(select(JobRun.duration_s).where(JobRun.duration_s.is_not(None))).all()]

        try:
            redis_client = get_redis_client()
            queue_length = redis_client.llen(settings.redis_queue_name)
        except Exception:
            queue_length = 0

        jobs_created_total = CounterMetricFamily("cronflow_jobs_created_total", "Total jobs created")
        jobs_created_total.add_metric([], total_jobs)
        yield jobs_created_total

        job_runs_total = CounterMetricFamily("cronflow_job_runs_total", "Total job runs by status", labels=["status"])
        for status, count in run_counts:
            job_runs_total.add_metric([status], count)
        yield job_runs_total

        queue_metric = GaugeMetricFamily("cronflow_queue_length", "Current Redis queue length")
        queue_metric.add_metric([], queue_length)
        yield queue_metric

        active_metric = GaugeMetricFamily("cronflow_jobs_active_total", "Active jobs that are not soft deleted")
        active_metric.add_metric([], active_jobs)
        yield active_metric

        histogram = HistogramMetricFamily(
            "cronflow_job_duration_seconds",
            "Observed job duration in seconds",
        )
        bucket_edges = [1, 5, 10, 30, 60, 120, 300, 600, 1800, 3600]
        if durations:
            sorted_durations = sorted(durations)
            cumulative = [
                (str(boundary), sum(1 for duration in sorted_durations if duration <= boundary))
                for boundary in bucket_edges
            ]
            cumulative.append(("+Inf", len(sorted_durations)))
            histogram.add_metric([], buckets=cumulative, sum_value=float(sum(sorted_durations)))
        else:
            empty_buckets = [(str(boundary), 0) for boundary in bucket_edges]
            empty_buckets.append(("+Inf", 0))
            histogram.add_metric([], buckets=empty_buckets, sum_value=0.0)
        yield histogram


def build_metrics_payload(session_factory) -> tuple[bytes, str]:
    registry = CollectorRegistry()
    registry.register(CronflowCollector(session_factory))
    return generate_latest(registry), CONTENT_TYPE_LATEST
