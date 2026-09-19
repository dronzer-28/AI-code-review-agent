"""Review-level Pydantic models."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from .enums import ReviewStatus


class ReviewRecord(BaseModel):
    review_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    pr_number: int
    repo: str
    status: ReviewStatus = ReviewStatus.QUEUED
    commit_sha: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    total_findings: int = 0
    overall_confidence: float = 0.0
    cost_usd: float = 0.0
    duration_seconds: float = 0.0
