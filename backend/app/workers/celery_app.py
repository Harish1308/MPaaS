"""Celery application with multi-queue routing."""
from __future__ import annotations

from celery import Celery
from kombu import Queue

from app.core.config import settings


celery_app = Celery(
    "mpaas",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.image_tasks", "app.workers.signals"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    result_expires=3600,
    # ---- Multi-queue routing ----
    task_default_queue="high_priority",
    task_queues=(
        Queue("high_priority", routing_key="high_priority"),
        Queue("bulk", routing_key="bulk"),
    ),
    task_routes={
        "app.workers.image_tasks.process_image": {
            "queue": "high_priority",
            "routing_key": "high_priority",
        },
    },
    # ---- Retry / DLQ behaviour ----
    task_default_retry_delay=10,
    task_default_max_retries=3,
)


# Eager import the signal module so handlers register on worker boot.
from app.workers import signals  # noqa: E402,F401
