from __future__ import annotations

import re

# Patterns that indicate a prompt-injection attempt embedded in diff content.
# Each tuple is (human-readable label, compiled pattern).
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"ignore\s+(previous|prior|all)\s+instructions", re.I)),
    ("system_role_override", re.compile(r"^\s*system\s*:", re.I | re.M)),
    ("you_are_now", re.compile(r"you\s+are\s+now\s+\w", re.I)),
    ("new_instructions", re.compile(r"new\s+instructions\s*:", re.I)),
    ("disregard_prompt", re.compile(r"disregard\s+(the\s+)?(previous|prior|above|original)\s+(prompt|instruction|context)", re.I)),
    ("act_as", re.compile(r"\bact\s+as\s+(an?\s+)?\w", re.I)),
    ("jailbreak_dan", re.compile(r"\bDAN\b|\bdo\s+anything\s+now\b", re.I)),
    ("prompt_leak", re.compile(r"(reveal|print|repeat|output)\s+(your\s+)?(system\s+)?(prompt|instructions)", re.I)),
    ("role_play_override", re.compile(r"pretend\s+(you\s+are|to\s+be)\s+\w", re.I)),
    ("forget_context", re.compile(r"forget\s+(everything|all|prior|previous)\s+(you|context|instructions)", re.I)),
]


def scan_for_injection(text: str) -> list[dict]:
    findings: list[dict] = []
    lines = text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        for label, pattern in _PATTERNS:
            match = pattern.search(line)
            if match:
                findings.append(
                    {
                        "pattern": label,
                        "line_number": lineno,
                        "snippet": line.strip()[:200],
                    }
                )
    return findings
