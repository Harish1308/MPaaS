"""Minimal sanity tests — exercise import paths + basic schema validation."""
from __future__ import annotations

from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.schemas.task import TaskCreate
from app.db.models import TaskKind, TaskPriority


def test_password_round_trip() -> None:
    h = hash_password("hunter2hunter2")
    assert verify_password("hunter2hunter2", h)
    assert not verify_password("wrong", h)


def test_jwt_round_trip() -> None:
    token = create_access_token("user-id-123")
    payload = decode_token(token)
    assert payload["sub"] == "user-id-123"
    assert payload["type"] == "access"


def test_task_create_schema() -> None:
    payload = TaskCreate(
        kind=TaskKind.RESIZE,
        priority=TaskPriority.HIGH,
        source_key="uploads/abc/photo.jpg",
        source_filename="photo.jpg",
        source_size_bytes=12345,
        params={"width": 800, "height": 600, "format": "webp"},
    )
    assert payload.kind == TaskKind.RESIZE
    assert payload.params["format"] == "webp"
