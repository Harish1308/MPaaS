"""Celery signal handlers — emit Prometheus metrics."""
from __future__ import annotations

import time
from typing import Any, Dict

from celery.signals import (
    task_failure,
    task_postrun,
    task_prerun,
    task_success,
)

from app.core.logging import get_logger
from app.core.metrics import (
    ACTIVE_TASKS,
    TASK_DURATION,
    TASKS_COMPLETED,
    TASKS_FAILED,
)


logger = get_logger(__name__)
_starts: Dict[str, float] = {}


def _queue_label(task: Any) -> str:
    try:
        return (task.request.delivery_info or {}).get("routing_key", "unknown")
    except AttributeError:
        return "unknown"


@task_prerun.connect
def _on_prerun(sender=None, task_id=None, task=None, **_: Any) -> None:
    queue = _queue_label(task)
    _starts[task_id] = time.monotonic()
    ACTIVE_TASKS.labels(queue=queue).inc()


@task_postrun.connect
def _on_postrun(sender=None, task_id=None, task=None, state=None, **_: Any) -> None:
    queue = _queue_label(task)
    started = _starts.pop(task_id, None)
    if started is not None:
        TASK_DURATION.labels(queue=queue, task_name=task.name).observe(
            time.monotonic() - started
        )
    ACTIVE_TASKS.labels(queue=queue).dec()


@task_success.connect
def _on_success(sender=None, **_: Any) -> None:
    queue = _queue_label(sender)
    TASKS_COMPLETED.labels(queue=queue, task_name=sender.name).inc()


@task_failure.connect
def _on_failure(sender=None, exception=None, **_: Any) -> None:
    queue = _queue_label(sender)
    TASKS_FAILED.labels(
        queue=queue,
        task_name=sender.name,
        exception=type(exception).__name__ if exception else "Unknown",
    ).inc()
