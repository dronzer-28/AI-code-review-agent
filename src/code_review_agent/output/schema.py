"""Pydantic schema for structured review findings."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["critical", "warning", "suggestion"]
Category = Literal["bug", "security", "style", "performance", "other"]


class Finding(BaseModel):
    file: str
    line: int = Field(ge=1)
    severity: Severity
    category: Category
    message: str
    suggestion: str | None = None

    def dedupe_key(self) -> tuple[str, int, str]:
        return (self.file, self.line, self.message.strip().lower())
