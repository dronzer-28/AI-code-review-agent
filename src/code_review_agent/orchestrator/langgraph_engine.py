"""LangGraph-based WorkflowEngine implementation."""
from __future__ import annotations

import asyncio
from dataclasses import asdict
from typing import Any

from ..config import Config
from .graph import build_review_graph
from .state import OrchestratorState


class LangGraphEngine:
    """Implements the WorkflowEngine Protocol using LangGraph."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.graph = build_review_graph()

    async def run(self, review_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        config_dict = asdict(self.config)

        initial_state: OrchestratorState = {
            "review_id": review_id,
            "pr_number": payload.get("pr_number", 0),
            "repo": payload.get("repo", self.config.github_repository or ""),
            "commit_sha": payload.get("commit_sha", ""),
            "diff": payload.get("diff", ""),
            "valid_lines": payload.get("valid_lines", {}),
            "rules": self.config.rules,
            "repo_root": payload.get("repo_root", "."),
            "config_dict": config_dict,
            "specialist_results": [],
            "status": "in_progress",
        }

        result = await asyncio.to_thread(self.graph.invoke, initial_state)

        return {
            "review_id": review_id,
            "status": result.get("status", "completed"),
            "findings": result.get("findings", []),
            "overall_confidence": result.get("overall_confidence", 0.0),
            "agreement_count": result.get("agreement_count", 0),
            "specialist_statuses": result.get("specialist_statuses", {}),
            "hitl_required": result.get("hitl_required", False),
        }

    async def resume(self, review_id: str, update: dict[str, Any]) -> dict[str, Any]:
        return {"review_id": review_id, "status": "resumed"}

    async def get_state(self, review_id: str) -> dict[str, Any] | None:
        return None
