"""Threshold-based alerting functions."""
from __future__ import annotations

from typing import Any

from .events import get_events_pool


async def check_rejection_rate(threshold: float = 0.5) -> dict[str, Any]:
    pool = get_events_pool()
    if pool is None:
        return {"alert": False, "rejection_rate": 0.0, "total_reviews": 0, "rejected": 0}

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT
                count(*) FILTER (WHERE event_type = 'review.completed') AS total,
                count(*) FILTER (
                    WHERE event_type = 'review.completed'
                    AND payload->>'status' = 'rejected'
                ) AS rejected
            FROM agent_events
            """,
        )

    total = row["total"]
    rejected = row["rejected"]
    rate = rejected / total if total > 0 else 0.0
    return {
        "alert": rate > threshold,
        "rejection_rate": round(rate, 3),
        "total_reviews": total,
        "rejected": rejected,
    }


async def check_cost_alert(daily_limit_usd: float = 50.0) -> dict[str, Any]:
    pool = get_events_pool()
    if pool is None:
        return {"alert": False, "total_cost_usd": 0.0, "daily_limit_usd": daily_limit_usd, "utilization_pct": 0.0}

    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT COALESCE(SUM(cost_usd), 0) AS total FROM agent_events WHERE ts >= CURRENT_DATE",
        )

    total_cost = float(row["total"])
    return {
        "alert": total_cost > daily_limit_usd * 0.8,
        "total_cost_usd": round(total_cost, 4),
        "daily_limit_usd": daily_limit_usd,
        "utilization_pct": round(total_cost / daily_limit_usd * 100, 1) if daily_limit_usd > 0 else 0,
    }
