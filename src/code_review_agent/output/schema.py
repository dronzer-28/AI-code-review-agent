"""Pydantic schema for structured review findings."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "warning", "suggestion"]
Category = Literal["bug", "security", "style", "performance", "other"]
AgentType = Literal["security", "quality", "tests", "docs", "performance"]


class Finding(BaseModel):
    agent_type: AgentType
    file: str
    line_start: int = Field(ge=1)
    line_end: int | None = Field(default=None, ge=1)
    severity: Severity
    category: Category
    summary: str
    suggestion: str | None = None
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    rationale: str | None = None
    agreed_by: list[AgentType] = Field(default_factory=list)

    @property
    def line(self) -> int:
        return self.line_start

    def dedupe_key(self) -> tuple[str, int, str]:
        return (self.file, self.line_start, self.summary.strip().lower())
