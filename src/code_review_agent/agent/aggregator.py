"""Aggregator: merges findings from specialists with confidence-aware dedup and agreement tracking."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from ..output.schema import Finding
from .base_specialist import SpecialistResult

logger = logging.getLogger("code_review_agent")

SEVERITY_ORDER = {"critical": 0, "warning": 1, "suggestion": 2}


@dataclass
class AggregatedReview:
    findings: list[Finding]
    specialist_statuses: dict[str, str]
    overall_confidence: float
    agreement_count: int


def aggregate(
    results: list[SpecialistResult],
    max_total: int = 15,
) -> AggregatedReview:
    statuses = {r.agent_type: r.status for r in results}
    for agent_type, status in statuses.items():
        if status == "error":
            result = next(r for r in results if r.agent_type == agent_type)
            logger.warning("[aggregator] %s failed: %s", agent_type, result.error)

    all_findings: list[Finding] = []
    for r in results:
        all_findings.extend(r.findings)

    merged, agreement_count = _deduplicate_with_agreement(all_findings)
    merged.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 99), -f.confidence))
    merged = merged[:max_total]

    overall_confidence = _compute_overall_confidence(merged) if merged else 0.0

    return AggregatedReview(
        findings=merged,
        specialist_statuses=statuses,
        overall_confidence=round(overall_confidence, 2),
        agreement_count=agreement_count,
    )


def _deduplicate_with_agreement(findings: list[Finding]) -> tuple[list[Finding], int]:
    """Deduplicate findings on the same file+line. When multiple agents flag the
    same location, keep the highest-confidence one and note which agents agreed."""
    groups: dict[tuple[str, int], list[Finding]] = {}
    for f in findings:
        key = (f.file, f.line_start)
        groups.setdefault(key, []).append(f)

    result: list[Finding] = []
    agreement_count = 0

    for location, group in groups.items():
        if len(group) == 1:
            result.append(group[0])
            continue

        agreement_count += 1
        group.sort(key=lambda f: (-f.confidence, SEVERITY_ORDER.get(f.severity, 99)))
        winner = group[0].model_copy()
        agreeing_agents = [
            f.agent_type for f in group[1:] if f.agent_type != winner.agent_type
        ]
        winner.agreed_by = list(set(agreeing_agents))
        winner.confidence = min(1.0, winner.confidence + 0.1 * len(winner.agreed_by))
        result.append(winner)

    return result, agreement_count


def _compute_overall_confidence(findings: list[Finding]) -> float:
    if not findings:
        return 0.0
    return sum(f.confidence for f in findings) / len(findings)
