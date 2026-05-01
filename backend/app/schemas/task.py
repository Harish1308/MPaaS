"""Task-related Pydantic schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import TaskKind, TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    """Request body for POST /tasks — references an already-uploaded object."""

    kind: TaskKind
    priority: TaskPriority = TaskPriority.HIGH
    source_key: str = Field(..., description="Object key returned by the upload endpoint.")
    source_filename: str
    source_size_bytes: int
    params: Dict[str, Any] = Field(default_factory=dict)


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: TaskKind
    priority: TaskPriority
    status: TaskStatus
    progress: int
    source_filename: str
    source_size_bytes: int
    result_bucket: Optional[str]
    result_key: Optional[str]
    error_message: Optional[str]
    params: Dict[str, Any]
    created_at: datetime
    started_at: Optional[datetime]
    finished_at: Optional[datetime]


class TaskUpdate(BaseModel):
    """Internal update payload pushed by Celery signals."""

    status: Optional[TaskStatus] = None
    progress: Optional[int] = None
    result_bucket: Optional[str] = None
    result_key: Optional[str] = None
    error_message: Optional[str] = None


class UploadResponse(BaseModel):
    object_key: str
    size_bytes: int
    filename: str
    content_type: str
