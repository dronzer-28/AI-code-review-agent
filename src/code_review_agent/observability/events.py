"""Emit and query agent events backed by the agent_events hypertable."""
from __future__ import annotations

import json
from typing import Any

import asyncpg
import structlog

from .workflow_context import get_review_id

logger = structlog.get_logger()

_pool: asyncpg.Pool | None = None


async def init_events_db(database_url: str) -> None:
    global _pool
    dsn = database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    _pool = await asyncpg.create_pool(dsn, min_size=1, max_size=5)


async def close_events_db() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_events_pool() -> asyncpg.Pool | None:
    return _pool


async def emit_agent_event(
    event_type: str,
    agent_type: str | None = None,
    payload: dict[str, Any] | None = None,
    duration_ms: int | None = None,
    tokens_in: int | None = None,
    tokens_out: int | None = None,
    cost_usd: float | None = None,
    review_id: str | None = None,
) -> None:
    rid = review_id or get_review_id()

    logger.info(
        "agent_event",
        event_type=event_type,
        agent_type=agent_type,
        review_id=rid,
    )

    if _pool is None:
        return

    try:
        async with _pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO agent_events
                    (review_id, agent_type, event_type, payload,
                     duration_ms, tokens_in, tokens_out, cost_usd)
                VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7, $8)
                """,
                rid,
                agent_type,
                event_type,
                json.dumps(payload or {}),
                duration_ms,
                tokens_in,
                tokens_out,
                cost_usd,
            )
    except Exception:
        logger.exception("agent_event.insert_failed")


async def get_trace(review_id: str) -> list[dict[str, Any]]:
    if _pool is None:
        return []

    async with _pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT ts, review_id, agent_type, event_type, payload,
                   duration_ms, tokens_in, tokens_out, cost_usd
            FROM agent_events
            WHERE review_id = $1
            ORDER BY ts
            """,
            review_id,
        )

    results = []
    for r in rows:
        entry = dict(r)
        entry["ts"] = entry["ts"].isoformat()
        if isinstance(entry["payload"], str):
            entry["payload"] = json.loads(entry["payload"])
        results.append(entry)
    return results
