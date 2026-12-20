"""Redis-backed idempotency key store for webhook deduplication."""
from __future__ import annotations

from redis.asyncio import Redis

from ..core.exceptions import IdempotencyDuplicate
from ..memory.redis_client import KEY_PREFIX

IDEM_PREFIX = f"{KEY_PREFIX}idem:"
DEFAULT_TTL_SECONDS = 86400  # 24 hours


async def check_and_set(
    redis: Redis, delivery_id: str, ttl: int = DEFAULT_TTL_SECONDS
) -> None:
    """Set an idempotency key if not already present; raise on duplicate."""
    key = f"{IDEM_PREFIX}{delivery_id}"
    was_set = await redis.set(key, "1", nx=True, ex=ttl)
    if not was_set:
        raise IdempotencyDuplicate(delivery_id)


async def exists(redis: Redis, delivery_id: str) -> bool:
    """Check whether a delivery has already been processed."""
    key = f"{IDEM_PREFIX}{delivery_id}"
    return bool(await redis.exists(key))
