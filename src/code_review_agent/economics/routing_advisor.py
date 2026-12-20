from __future__ import annotations

_HAIKU = "claude-haiku-4-5-20251001"
_SONNET = "claude-sonnet-4-6"


def suggest_model(budget_remaining: float, task_complexity: str) -> str:
    if budget_remaining < 5:
        return _HAIKU
    if task_complexity == "high":
        return _SONNET
    return _HAIKU
