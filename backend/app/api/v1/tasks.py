"""Task management endpoints — create, list, get, cancel."""
from __future__ import annotations

import uuid
from typing import List, Optional

from celery.result import AsyncResult
from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession, RateLimited
from app.core.config import settings
from app.core.logging import get_logger
from app.core.metrics import TASKS_ENQUEUED
from app.crud import task as task_crud
from app.db.models import MediaTask, TaskPriority, TaskStatus
from app.schemas.task import TaskCreate, TaskRead
from app.services import storage
from app.workers.celery_app import celery_app


logger = get_logger(__name__)
router = APIRouter(prefix="/tasks", tags=["tasks"])


CELERY_TASK_NAME = "app.workers.image_tasks.process_image"


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    current: RateLimited,
    db: DbSession,
) -> TaskRead:
    """Create a media task and dispatch it to Celery."""
    task = MediaTask(
        owner_id=current.id,
        kind=payload.kind,
        priority=payload.priority,
        source_bucket=settings.minio_bucket_uploads,
        source_key=payload.source_key,
        source_filename=payload.source_filename,
        source_size_bytes=payload.source_size_bytes,
        params=payload.params,
        status=TaskStatus.PENDING,
    )
    task = await task_crud.create(db, task)

    queue = (
        "high_priority"
        if payload.priority == TaskPriority.HIGH
        else "bulk"
    )

    async_result = celery_app.send_task(
        CELERY_TASK_NAME,
        kwargs={
            "task_id": str(task.id),
            "user_id": str(current.id),
        },
        queue=queue,
    )
    await task_crud.attach_celery_id(db, task, async_result.id)
    TASKS_ENQUEUED.labels(queue=queue, task_name=CELERY_TASK_NAME).inc()
    logger.info(
        "task.enqueued",
        task_id=str(task.id),
        queue=queue,
        celery_id=async_result.id,
    )
    return TaskRead.model_validate(task)


@router.get("", response_model=List[TaskRead])
async def list_tasks(
    current: CurrentUser,
    db: DbSession,
    status_filter: Optional[TaskStatus] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> List[TaskRead]:
    items = await task_crud.list_for_user(
        db, current.id, status=status_filter, limit=limit, offset=offset
    )
    return [TaskRead.model_validate(t) for t in items]


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: uuid.UUID, current: CurrentUser, db: DbSession
) -> TaskRead:
    task = await task_crud.get(db, task_id, owner_id=current.id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskRead.model_validate(task)


@router.get("/{task_id}/download")
async def download_task_result(
    task_id: uuid.UUID, current: CurrentUser, db: DbSession
) -> dict:
    """Return a presigned URL to fetch the result artifact."""
    task = await task_crud.get(db, task_id, owner_id=current.id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != TaskStatus.SUCCESS or not task.result_key:
        raise HTTPException(
            status_code=409, detail="Task has no completed artifact"
        )
    url = storage.presigned_get_url(task.result_bucket, task.result_key)
    return {"url": url, "expires_minutes": 60}


@router.post("/{task_id}/cancel", response_model=TaskRead)
async def cancel_task(
    task_id: uuid.UUID, current: CurrentUser, db: DbSession
) -> TaskRead:
    task = await task_crud.get(db, task_id, owner_id=current.id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status in (TaskStatus.SUCCESS, TaskStatus.FAILED, TaskStatus.CANCELLED):
        return TaskRead.model_validate(task)

    if task.celery_task_id:
        AsyncResult(task.celery_task_id, app=celery_app).revoke(terminate=True)
    task.status = TaskStatus.CANCELLED
    await db.commit()
    await db.refresh(task)
    return TaskRead.model_validate(task)
