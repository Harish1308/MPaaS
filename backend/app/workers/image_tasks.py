"""Image processing Celery tasks (Pillow-based).

Each task:
  1. Pulls the source object from MinIO.
  2. Performs the requested transformation.
  3. Writes the result to the artifacts bucket.
  4. Updates the DB row + publishes a Redis event.

DB writes here use the **sync** SQLAlchemy engine — Celery isn't asyncio,
and mixing event loops inside a worker is asking for trouble.
"""
from __future__ import annotations

import io
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from PIL import Image
from celery import Task
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.logging import get_logger
from app.db.models import MediaTask, TaskKind, TaskStatus
from app.services import storage
from app.services.pubsub import publish_sync
from app.workers.celery_app import celery_app


logger = get_logger(__name__)

# ---- Sync engine for worker DB access ----
_sync_engine = create_engine(
    settings.sync_database_url, pool_pre_ping=True, future=True
)
_SyncSession = sessionmaker(bind=_sync_engine, expire_on_commit=False, future=True)


# ---------------- helpers ----------------
def _publish(user_id: uuid.UUID | str, task: MediaTask, **extra: Any) -> None:
    publish_sync(
        user_id,
        {
            "type": "task.update",
            "task_id": str(task.id),
            "status": task.status.value if task.status else None,
            "progress": task.progress,
            "result_key": task.result_key,
            "error": task.error_message,
            "ts": datetime.now(timezone.utc).isoformat(),
            **extra,
        },
    )


def _process_pillow(
    img: Image.Image, kind: TaskKind, params: Dict[str, Any]
) -> tuple[bytes, str, str]:
    """Run the Pillow transformation. Returns (bytes, content_type, ext)."""
    fmt = params.get("format", "JPEG").upper()
    if fmt == "JPG":
        fmt = "JPEG"

    if kind == TaskKind.RESIZE:
        w = int(params.get("width", 1024))
        h = int(params.get("height", 1024))
        img = img.copy()
        img.thumbnail((w, h), Image.LANCZOS)
    elif kind == TaskKind.THUMBNAIL:
        size = int(params.get("size", 256))
        img = img.copy()
        img.thumbnail((size, size), Image.LANCZOS)
    elif kind == TaskKind.CONVERT:
        # Just re-encode in the requested format.
        pass
    else:  # pragma: no cover - guarded by enum
        raise ValueError(f"Unsupported kind: {kind}")

    if fmt == "JPEG" and img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    buf = io.BytesIO()
    save_kwargs: Dict[str, Any] = {"format": fmt}
    if fmt == "JPEG":
        save_kwargs["quality"] = int(params.get("quality", 85))
        save_kwargs["optimize"] = True
    elif fmt == "WEBP":
        save_kwargs["quality"] = int(params.get("quality", 85))
    elif fmt == "PNG":
        save_kwargs["optimize"] = True
    img.save(buf, **save_kwargs)
    buf.seek(0)
    ext_map = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
    ext = ext_map.get(fmt, fmt.lower())
    ctype = f"image/{ext if ext != 'jpg' else 'jpeg'}"
    return buf.getvalue(), ctype, ext


# ---------------- task ----------------
@celery_app.task(
    name="app.workers.image_tasks.process_image",
    bind=True,
    acks_late=True,
    autoretry_for=(IOError, OSError),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=3,
)
def process_image(self: Task, *, task_id: str, user_id: str) -> Dict[str, Any]:
    """Process an image task end-to-end."""
    db: Session = _SyncSession()
    started = time.monotonic()
    try:
        task = db.get(MediaTask, uuid.UUID(task_id))
        if task is None:
            logger.error("worker.task_missing", task_id=task_id)
            return {"ok": False, "reason": "not_found"}

        # ---- mark RUNNING ----
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now(timezone.utc)
        task.progress = 5
        db.commit()
        db.refresh(task)
        _publish(user_id, task)

        # ---- fetch source ----
        body, _ = storage.get_object_sync(task.source_bucket, task.source_key)
        task.progress = 30
        db.commit()
        _publish(user_id, task)

        # ---- transform ----
        with Image.open(io.BytesIO(body)) as img:
            out_bytes, ctype, ext = _process_pillow(img, task.kind, task.params or {})
        task.progress = 70
        db.commit()
        _publish(user_id, task)

        # ---- upload result ----
        result_key = f"results/{user_id}/{task.id}.{ext}"
        storage.put_object_sync(
            settings.minio_bucket_artifacts,
            result_key,
            io.BytesIO(out_bytes),
            length=len(out_bytes),
            content_type=ctype,
        )

        # ---- mark SUCCESS ----
        task.result_bucket = settings.minio_bucket_artifacts
        task.result_key = result_key
        task.status = TaskStatus.SUCCESS
        task.progress = 100
        task.finished_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(task)
        _publish(user_id, task)

        elapsed = time.monotonic() - started
        logger.info(
            "worker.task_done",
            task_id=task_id,
            kind=task.kind.value,
            elapsed_s=round(elapsed, 3),
            output_bytes=len(out_bytes),
        )
        return {"ok": True, "result_key": result_key, "elapsed_s": elapsed}

    except Exception as exc:
        db.rollback()
        # Only mark FAILED when we won't retry (otherwise the retried run
        # will reset the status to RUNNING and eventually SUCCESS).
        retryable = isinstance(exc, (IOError, OSError))
        retries_left = self.max_retries - self.request.retries
        will_retry = retryable and retries_left > 0
        task = db.get(MediaTask, uuid.UUID(task_id))
        if task is not None and not will_retry:
            task.status = TaskStatus.FAILED
            task.error_message = f"{type(exc).__name__}: {exc}"
            task.finished_at = datetime.now(timezone.utc)
            db.commit()
            _publish(user_id, task, exception=type(exc).__name__)
        logger.exception(
            "worker.task_failed",
            task_id=task_id,
            will_retry=will_retry,
            retries_left=retries_left,
        )
        raise
    finally:
        db.close()
