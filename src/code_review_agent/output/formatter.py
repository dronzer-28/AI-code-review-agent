"""Format findings into summary text and determine check conclusion."""
from __future__ import annotations

from collections import Counter

from .schema import Finding


def build_summary(findings: list[Finding]) -> str:
    if not findings:
        return "## AI Code Review\n\nNo issues found. LGTM."
    by_sev = Counter(f.severity for f in findings)
    by_cat = Counter(f.category for f in findings)
    lines = [
        "## AI Code Review",
        "",
        f"Found **{len(findings)}** issue(s).",
        "",
        "**By severity:**",
    ]
    for sev in ("critical", "warning", "suggestion"):
        if by_sev.get(sev):
            lines.append(f"- {sev}: {by_sev[sev]}")
    lines.append("")
    lines.append("**By category:**")
    for cat, n in by_cat.most_common():
        lines.append(f"- {cat}: {n}")
    return "\n".join(lines)


def conclusion_for(findings: list[Finding], blocking: str = "critical") -> str:
    order = ["suggestion", "warning", "critical"]
    block_level = order.index(blocking) if blocking in order else 2
    for f in findings:
        if f.severity in order and order.index(f.severity) >= block_level:
            return "failure"
    return "success"
