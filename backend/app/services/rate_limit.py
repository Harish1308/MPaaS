"""Sliding-window rate limiter implemented in Redis.

Each request increments a per-identity counter keyed to the current
minute and sets a 60s TTL. Cheap, atomic via INCR + EXPIRE pipeline,
and good enough for the demo. Swap in a token bucket if you need bursts.
"""
from __future__ import annotations

import time
from typing import Optional

import redis.asyncio as redis

from app.core.config import settings

_redis: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def check_rate_limit(identity: str, *, limit: Optional[int] = None) -> tuple[bool, int]:
    """Return (allowed, remaining)."""
    cap = limit or settings.rate_limit_per_minute
    bucket = int(time.time() // 60)
    key = f"rl:{identity}:{bucket}"

    r = get_redis()
    pipe = r.pipeline()
    pipe.incr(key, 1)
    pipe.expire(key, 65)
    count, _ = await pipe.execute()

    remaining = max(0, cap - int(count))
    return int(count) <= cap, remaining
