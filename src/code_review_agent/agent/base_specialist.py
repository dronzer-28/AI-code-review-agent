"""Base specialist agent — shared shape for all domain-specific reviewers."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..config import Config
from ..llm.base import LLMProvider, Message
from ..llm.factory import create_provider_for_specialist
from ..output.schema import Finding
from .prompts import SPECIALIST_PROMPTS, build_specialist_user_prompt
from .tools import TOOL_SPECS, run_tool

logger = logging.getLogger("code_review_agent")


@dataclass
class SpecialistResult:
    agent_type: str
    status: str  # "success" | "error"
    findings: list[Finding] = field(default_factory=list)
    error: str | None = None
    iterations_used: int = 0
    duration_seconds: float = 0.0


class BaseSpecialist:
    """Shared agent shape: budget guard, LLM loop, event emission, error handling.

    Subclasses can override `post_process` to add domain-specific filtering.
    """

    def __init__(self, agent_type: str, config: Config) -> None:
        self.agent_type = agent_type
        self.config = config
        self.max_iterations = config.specialist_max_iterations
        self.max_findings = config.max_findings_per_specialist

    def run(
        self,
        diff: str,
        rules: list[str],
        valid_lines: dict[str, list[int]],
        repo_root: Path,
    ) -> SpecialistResult:
        start_time = time.monotonic()
        logger.info("[%s] starting review", self.agent_type)

        try:
            llm = create_provider_for_specialist(self.agent_type, self.config)
        except Exception as exc:
            return self._error_result(str(exc), 0, start_time)

        system_prompt = SPECIALIST_PROMPTS[self.agent_type]
        user_prompt = build_specialist_user_prompt(
            diff=diff,
            specialist=self.agent_type,
            rules=rules,
            max_findings=self.max_findings,
        )

        messages: list[Message] = [
            Message(role="system", content=system_prompt),
            Message(role="user", content=user_prompt),
        ]
        findings: list[Finding] = []
        iterations = 0

        for iteration in range(1, self.max_iterations + 1):
            iterations = iteration

            try:
                resp = llm.chat(messages, TOOL_SPECS)
            except Exception as exc:
                logger.error("[%s] LLM call failed on iteration %d: %s", self.agent_type, iteration, exc)
                return self._error_result(str(exc), iterations, start_time, findings)

            messages.append(
                Message(role="assistant", content=resp.content, tool_calls=resp.tool_calls)
            )

            if not resp.tool_calls:
                logger.info("[%s] finished after %d iterations", self.agent_type, iteration)
                break

            if iterations >= self.max_iterations:
                logger.warning("[%s] hit iteration budget (%d)", self.agent_type, self.max_iterations)
                break

            for tc in resp.tool_calls:
                result = run_tool(
                    tc.name,
                    tc.arguments,
                    repo_root=repo_root,
                    valid_lines=valid_lines,
                    findings=findings,
                    max_findings=self.max_findings,
                    agent_type=self.agent_type,
                )
                messages.append(
                    Message(role="tool", content=result, tool_call_id=tc.id, name=tc.name)
                )

        findings = self.post_process(findings)
        duration = time.monotonic() - start_time
        logger.info(
            "[%s] completed: %d findings in %.1fs (%d iterations)",
            self.agent_type, len(findings), duration, iterations,
        )

        return SpecialistResult(
            agent_type=self.agent_type,
            status="success",
            findings=findings,
            iterations_used=iterations,
            duration_seconds=round(duration, 2),
        )

    def post_process(self, findings: list[Finding]) -> list[Finding]:
        """Override in subclasses for domain-specific filtering."""
        return findings

    def _error_result(
        self,
        error: str,
        iterations: int,
        start_time: float,
        partial_findings: list[Finding] | None = None,
    ) -> SpecialistResult:
        duration = time.monotonic() - start_time
        logger.error("[%s] failed: %s", self.agent_type, error)
        return SpecialistResult(
            agent_type=self.agent_type,
            status="error",
            findings=partial_findings or [],
            error=error,
            iterations_used=iterations,
            duration_seconds=round(duration, 2),
        )


class SecuritySpecialist(BaseSpecialist):
    def __init__(self, config: Config) -> None:
        super().__init__("security", config)


class QualitySpecialist(BaseSpecialist):
    def __init__(self, config: Config) -> None:
        super().__init__("quality", config)


class TestsSpecialist(BaseSpecialist):
    def __init__(self, config: Config) -> None:
        super().__init__("tests", config)


class DocsSpecialist(BaseSpecialist):
    def __init__(self, config: Config) -> None:
        super().__init__("docs", config)


class PerformanceSpecialist(BaseSpecialist):
    def __init__(self, config: Config) -> None:
        super().__init__("performance", config)


SPECIALIST_CLASSES: dict[str, type[BaseSpecialist]] = {
    "security": SecuritySpecialist,
    "quality": QualitySpecialist,
    "tests": TestsSpecialist,
    "docs": DocsSpecialist,
    "performance": PerformanceSpecialist,
}
