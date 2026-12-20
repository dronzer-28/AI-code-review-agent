from __future__ import annotations

import re

_REDACTED = "***REDACTED***"

# Each pattern targets the secret value portion via a capture group so that
# surrounding context (e.g. key name, quotes) is preserved in the output.
_RULES: list[re.Pattern[str]] = [
    # AWS access key IDs (always start with AKIA)
    re.compile(r"(AKIA[0-9A-Z]{16})", re.ASCII),
    # GitHub tokens
    re.compile(r"(gh[pos]_[A-Za-z0-9]{36,})", re.ASCII),
    re.compile(r"(github_pat_[A-Za-z0-9_]{36,})", re.ASCII),
    # Generic assignment patterns:  key = "value"  /  key: value
    re.compile(
        r"(?i)((?:password|passwd|secret|api[_-]?key|auth[_-]?token|access[_-]?token|private[_-]?key)\s*[=:]\s*['\"]?)([A-Za-z0-9+/\-_.]{8,}['\"]?)"
    ),
    # Bearer tokens in Authorization headers
    re.compile(r"(Bearer\s+)([A-Za-z0-9\-._~+/]+=*)", re.I),
    # Base64-ish blobs that follow common env-var names
    re.compile(
        r"(?i)((?:DATABASE_URL|DB_PASSWORD|REDIS_URL|SECRET_KEY)\s*[=:]\s*)(\S+)"
    ),
]


def mask_secrets(text: str) -> str:
    result = text
    for pattern in _RULES:
        groups = pattern.groupindex or {}
        if pattern.groups == 1:
            # Single capture group — replace the entire match value.
            result = pattern.sub(_REDACTED, result)
        else:
            # Two capture groups: group 1 is the label/prefix, group 2 is the secret.
            result = pattern.sub(lambda m: m.group(1) + _REDACTED, result)
    return result
