"""Typed orchestrator state for the LangGraph review workflow."""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from ..agent.base_specialist import SpecialistResult
from ..output.schema import Finding


class OrchestratorState(TypedDict, total=False):
    review_id: str
    pr_number: int
    repo: str
    commit_sha: str
    diff: str
    valid_lines: dict[str, list[int]]
    rules: list[str]
    repo_root: str
    config_dict: dict[str, Any]
    specialist_results: Annotated[list[SpecialistResult], operator.add]
    findings: list[Finding]
    overall_confidence: float
    agreement_count: int
    specialist_statuses: dict[str, str]
    status: str
    hitl_required: bool
    error: str | None


class SpecialistInput(TypedDict):
    """Input passed to each specialist via Send()."""
    specialist_name: str
    review_id: str
    diff: str
    valid_lines: dict[str, list[int]]
    rules: list[str]
    repo_root: str
    config_dict: dict[str, Any]
