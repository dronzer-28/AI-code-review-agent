"""Shared enumerations used across the agent."""
from __future__ import annotations

from enum import StrEnum


class ReviewStatus(StrEnum):
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    HITL_PENDING = "hitl_pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"


class Severity(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"
    SUGGESTION = "suggestion"


class Category(StrEnum):
    BUG = "bug"
    SECURITY = "security"
    STYLE = "style"
    PERFORMANCE = "performance"
    OTHER = "other"


class AgentType(StrEnum):
    SECURITY = "security"
    QUALITY = "quality"
    TESTS = "tests"
    DOCS = "docs"
    PERFORMANCE = "performance"


class HITLDecision(StrEnum):
    APPROVE = "approve"
    REJECT = "reject"
    EDIT = "edit"
    DISPUTE = "dispute"
