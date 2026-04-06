"""LangGraph agent state."""
from __future__ import annotations

from typing import TypedDict

from ..llm.base import Message
from ..output.schema import Finding


class AgentState(TypedDict, total=False):
    pr_number: int
    repo_root: str
    diff: str
    files: dict[str, str]          # path -> full content cache
    valid_lines: dict[str, list[int]]  # file -> added line numbers
    rules: list[str]
    messages: list[Message]
    findings: list[Finding]
    iterations: int
    max_iterations: int
    max_findings: int
