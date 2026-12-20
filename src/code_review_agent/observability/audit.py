"""Audit trail and trace queries."""
from __future__ import annotations

from typing import Any

from .events import get_trace


async def get_audit_trail(review_id: str) -> list[dict[str, Any]]:
    events = await get_trace(review_id)
    trail = []
    for e in events:
        trail.append({
            "timestamp": e["ts"],
            "event": e["event_type"],
            "agent": e.get("agent_type"),
            "duration_ms": e.get("duration_ms"),
            "cost_usd": e.get("cost_usd"),
        })
    return trail
