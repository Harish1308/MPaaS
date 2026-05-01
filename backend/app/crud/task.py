"""MediaTask CRUD helpers."""
from __future__ import annotations

import uuid
from typing import List, Optional, Sequence

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import MediaTask, TaskStatus
from app.schemas.task import TaskUpdate


async def create(db: AsyncSession, task: MediaTask) -> MediaTask:
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task


async def get(
    db: AsyncSession, task_id: uuid.UUID, owner_id: Optional[uuid.UUID] = None
) -> Optional[MediaTask]:
    stmt = select(MediaTask).where(MediaTask.id == task_id)
    if owner_id is not None:
        stmt = stmt.where(MediaTask.owner_id == owner_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def list_for_user(
    db: AsyncSession,
    owner_id: uuid.UUID,
    *,
    status: Optional[TaskStatus] = None,
    limit: int = 50,
    offset: int = 0,
) -> Sequence[MediaTask]:
    stmt = (
        select(MediaTask)
        .where(MediaTask.owner_id == owner_id)
        .order_by(desc(MediaTask.created_at))
        .limit(limit)
        .offset(offset)
    )
    if status is not None:
        stmt = stmt.where(MediaTask.status == status)
    result = await db.execute(stmt)
    return result.scalars().all()


async def update_fields(
    db: AsyncSession, task: MediaTask, payload: TaskUpdate
) -> MediaTask:
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(task, k, v)
    await db.commit()
    await db.refresh(task)
    return task


async def attach_celery_id(
    db: AsyncSession, task: MediaTask, celery_task_id: str
) -> MediaTask:
    task.celery_task_id = celery_task_id
    task.status = TaskStatus.QUEUED
    await db.commit()
    await db.refresh(task)
    return task
