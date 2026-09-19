"""Abstract workflow engine protocol — hides LangGraph, swappable to Temporal later."""
from __future__ import annotations

from typing import Any, Protocol


class WorkflowEngine(Protocol):
    """Contract for orchestrating a PR review workflow."""

    async def run(self, review_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Start a new review workflow and return the final state."""
        ...

    async def resume(self, review_id: str, update: dict[str, Any]) -> dict[str, Any]:
        """Resume a paused workflow (e.g. after HITL approval)."""
        ...

    async def get_state(self, review_id: str) -> dict[str, Any] | None:
        """Return the current state of a workflow, or None if not found."""
        ...
