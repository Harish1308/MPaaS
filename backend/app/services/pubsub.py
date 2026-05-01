"""Redis pub/sub used to fan-out task updates from Celery workers
back to the API's WebSocket clients.

Channel layout: `task-events:<user_id>` — one channel per user so the
WebSocket only subscribes to events relevant to the connected client.
"""
from __future__ import annotations

import json
import uuid
from typing import Any, AsyncIterator, Dict, Optional

import redis
import redis.asyncio as aredis

from app.core.config import settings

_async_client: Optional[aredis.Redis] = None
_sync_client: Optional[redis.Redis] = None


def get_async() -> aredis.Redis:
    global _async_client
    if _async_client is None:
        _async_client = aredis.from_url(settings.redis_url, decode_responses=True)
    return _async_client


def get_sync() -> redis.Redis:
    """Sync client for use inside Celery workers."""
    global _sync_client
    if _sync_client is None:
        _sync_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
    return _sync_client


def channel_for(user_id: uuid.UUID | str) -> str:
    return f"task-events:{user_id}"


def publish_sync(user_id: uuid.UUID | str, event: Dict[str, Any]) -> None:
    """Publish an event from a worker (synchronous context)."""
    get_sync().publish(channel_for(user_id), json.dumps(event, default=str))


async def subscribe(user_id: uuid.UUID | str) -> AsyncIterator[Dict[str, Any]]:
    """Async generator yielding events for a single user."""
    pubsub = get_async().pubsub()
    await pubsub.subscribe(channel_for(user_id))
    try:
        async for message in pubsub.listen():
            if message.get("type") != "message":
                continue
            try:
                yield json.loads(message["data"])
            except (TypeError, ValueError):
                continue
    finally:
        await pubsub.unsubscribe(channel_for(user_id))
        await pubsub.close()
