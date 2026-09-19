"""Format findings into summary text and determine check conclusion."""
from __future__ import annotations

from collections import Counter

from ..agent.aggregator import AggregatedReview
from .schema import Finding


def build_summary(review: AggregatedReview) -> str:
    findings = review.findings
    if not findings:
        return "## AI Code Review\n\nNo issues found. LGTM."

    by_sev = Counter(f.severity for f in findings)
    by_cat = Counter(f.category for f in findings)
    lines = [
        "## AI Code Review",
        "",
        f"Found **{len(findings)}** issue(s). Overall confidence: **{review.overall_confidence:.0%}**",
        "",
    ]

    if review.agreement_count:
        lines.append(
            f"_{review.agreement_count} finding(s) independently flagged by multiple specialists._"
        )
        lines.append("")

    lines.append("**By severity:**")
    for sev in ("critical", "warning", "suggestion"):
        if by_sev.get(sev):
            lines.append(f"- {sev}: {by_sev[sev]}")
    lines.append("")
    lines.append("**By category:**")
    for cat, n in by_cat.most_common():
        lines.append(f"- {cat}: {n}")

    lines.append("")
    lines.append("**Specialist statuses:**")
    for agent, status in review.specialist_statuses.items():
        icon = "pass" if status == "success" else "FAIL"
        lines.append(f"- {agent}: {icon}")

    return "\n".join(lines)


def conclusion_for(findings: list[Finding], blocking: str = "critical") -> str:
    order = ["suggestion", "warning", "critical"]
    block_level = order.index(blocking) if blocking in order else 2
    for f in findings:
        if f.severity in order and order.index(f.severity) >= block_level:
            return "failure"
    return "success"
