"""Custom Prometheus metrics surfaced under /metrics.

The `prometheus-fastapi-instrumentator` package handles HTTP latency /
status-code histograms automatically. This module adds *domain*-level
counters so Grafana dashboards can show task throughput, queue health,
and processing latency.
"""
from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

# ---- HTTP-side custom counters (in addition to instrumentator defaults) ----
UPLOADS_TOTAL = Counter(
    "mpaas_uploads_total",
    "Number of file uploads accepted by the API.",
    ["media_type"],
)

UPLOAD_BYTES = Counter(
    "mpaas_upload_bytes_total",
    "Total bytes received via upload endpoints.",
)

# ---- Worker-side metrics ----
TASKS_ENQUEUED = Counter(
    "mpaas_tasks_enqueued_total",
    "Tasks pushed onto Celery queues.",
    ["queue", "task_name"],
)

TASKS_COMPLETED = Counter(
    "mpaas_tasks_completed_total",
    "Tasks that finished successfully.",
    ["queue", "task_name"],
)

TASKS_FAILED = Counter(
    "mpaas_tasks_failed_total",
    "Tasks that raised an unhandled exception.",
    ["queue", "task_name", "exception"],
)

TASK_DURATION = Histogram(
    "mpaas_task_duration_seconds",
    "Wall-clock duration of a Celery task.",
    ["queue", "task_name"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60, 120, 300),
)

ACTIVE_TASKS = Gauge(
    "mpaas_active_tasks",
    "Tasks currently running on workers.",
    ["queue"],
)
