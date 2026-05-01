"""WebSocket endpoint for live task updates.

Clients connect to `/api/v1/ws/tasks?token=...` and receive a stream of
events for *their own* tasks. Worker signals publish events to Redis,
and this endpoint subscribes to the user's channel.
"""
from __future__ import annotations

import asyncio
import uuid

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from app.core.logging import get_logger
from app.core.security import JWTError, decode_token
from app.services.pubsub import subscribe


logger = get_logger(__name__)
router = APIRouter(prefix="/ws", tags=["websocket"])


@router.websocket("/tasks")
async def task_events(
    websocket: WebSocket,
    token: str = Query(..., description="Access token"),
) -> None:
    """Push task events for the authenticated user."""
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            raise JWTError("wrong_token_type")
        user_id = uuid.UUID(payload["sub"])
    except (JWTError, KeyError, ValueError):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    logger.info("ws.connected", user_id=str(user_id))

    pump_task: asyncio.Task | None = None
    try:
        async def pump() -> None:
            async for event in subscribe(user_id):
                await websocket.send_json(event)

        pump_task = asyncio.create_task(pump())

        # Keep the connection alive — also drain any client pings.
        while True:
            msg = await websocket.receive_text()
            if msg.lower() == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        logger.info("ws.disconnected", user_id=str(user_id))
    finally:
        if pump_task:
            pump_task.cancel()
