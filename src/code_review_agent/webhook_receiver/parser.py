"""Parse GitHub pull_request webhook payloads into WebhookEvent models."""
from __future__ import annotations

from typing import Any

from ..models.webhook import WebhookEvent

HANDLED_ACTIONS = {"opened", "synchronize", "reopened"}


def parse_pr_webhook(delivery_id: str, payload: dict[str, Any]) -> WebhookEvent | None:
    """Parse a pull_request webhook payload. Returns None if the action is not handled."""
    action = payload.get("action", "")
    if action not in HANDLED_ACTIONS:
        return None

    pr = payload.get("pull_request", {})
    repo = payload.get("repository", {})

    return WebhookEvent(
        delivery_id=delivery_id,
        action=action,
        pr_number=pr.get("number", 0),
        repo=repo.get("full_name", ""),
        commit_sha=pr.get("head", {}).get("sha", ""),
        sender=payload.get("sender", {}).get("login", ""),
        base_branch=pr.get("base", {}).get("ref", ""),
        head_branch=pr.get("head", {}).get("ref", ""),
    )
