"""API request/response Pydantic models."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ReviewSummary(BaseModel):
    review_id: str
    pr_number: int
    repo: str
    status: str
    total_findings: int
    overall_confidence: float
    cost_usd: float
    created_at: datetime


class ReviewDetail(ReviewSummary):
    commit_sha: str
    duration_seconds: float
    updated_at: datetime
    findings: list[FindingOut]


class FindingOut(BaseModel):
    id: int
    agent_type: str
    file_path: str
    line_start: int
    line_end: int | None
    severity: str
    category: str
    summary: str
    suggestion: str | None
    confidence: float
    rationale: str | None
    agreed_by: list[str]


# Fix forward reference
ReviewDetail.model_rebuild()


class QueueStatus(BaseModel):
    pending_jobs: int
    active_jobs: int


class HITLItem(BaseModel):
    id: int
    review_id: str
    status: str
    reason: str | None
    created_at: datetime


class HITLAction(BaseModel):
    decision: str
    comment: str | None = None
    reviewer: str | None = None
    finding_id: int | None = None
    review_id: str | None = None
