"""Redis connection factory and health check."""
from __future__ import annotations

from redis.asyncio import Redis

_pool: Redis | None = None

KEY_PREFIX = "review-agent:"


def get_redis() -> Redis:
    if _pool is None:
        raise RuntimeError("Redis not initialized — call init_redis() first")
    return _pool


async def init_redis(redis_url: str) -> Redis:
    global _pool
    _pool = Redis.from_url(redis_url, decode_responses=True)
    await _pool.ping()
    return _pool


async def close_redis() -> None:
    global _pool
    if _pool is not None:
        await _pool.aclose()
        _pool = None


async def health_check() -> bool:
    if _pool is None:
        return False
    try:
        return await _pool.ping()
    except Exception:
        return False
