"""Read-only access to cost data from the agent_events hypertable."""
from __future__ import annotations

from ..observability.events import get_events_pool


class CostRepository:
    async def get_daily_spend(self) -> float:
        pool = get_events_pool()
        if pool is None:
            return 0.0
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT COALESCE(SUM(cost_usd), 0) AS total FROM agent_events WHERE ts >= CURRENT_DATE",
            )
        return float(row["total"])

    async def get_agent_costs(self, agent_type: str) -> dict:
        pool = get_events_pool()
        if pool is None:
            return {"total_cost": 0.0, "total_tokens_in": 0, "total_tokens_out": 0, "event_count": 0}
        async with pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT
                    COALESCE(SUM(cost_usd), 0) AS total_cost,
                    COALESCE(SUM(tokens_in), 0) AS total_tokens_in,
                    COALESCE(SUM(tokens_out), 0) AS total_tokens_out,
                    count(*) AS event_count
                FROM agent_events
                WHERE agent_type = $1
                """,
                agent_type,
            )
        return {
            "total_cost": float(row["total_cost"]),
            "total_tokens_in": int(row["total_tokens_in"]),
            "total_tokens_out": int(row["total_tokens_out"]),
            "event_count": int(row["event_count"]),
        }

    async def get_review_cost(self, review_id: str) -> dict:
        pool = get_events_pool()
        if pool is None:
            return {
                "review_id": review_id, "total_cost": 0.0,
                "total_tokens_in": 0, "total_tokens_out": 0,
                "event_count": 0, "cost_by_agent": {},
            }
        async with pool.acquire() as conn:
            summary = await conn.fetchrow(
                """
                SELECT
                    COALESCE(SUM(cost_usd), 0) AS total_cost,
                    COALESCE(SUM(tokens_in), 0) AS total_tokens_in,
                    COALESCE(SUM(tokens_out), 0) AS total_tokens_out,
                    count(*) AS event_count
                FROM agent_events
                WHERE review_id = $1
                """,
                review_id,
            )
            by_agent = await conn.fetch(
                """
                SELECT COALESCE(agent_type, 'unknown') AS agent,
                       COALESCE(SUM(cost_usd), 0) AS cost
                FROM agent_events
                WHERE review_id = $1
                GROUP BY agent_type
                """,
                review_id,
            )
        return {
            "review_id": review_id,
            "total_cost": float(summary["total_cost"]),
            "total_tokens_in": int(summary["total_tokens_in"]),
            "total_tokens_out": int(summary["total_tokens_out"]),
            "event_count": int(summary["event_count"]),
            "cost_by_agent": {r["agent"]: float(r["cost"]) for r in by_agent},
        }
