"""Webhook payload models."""
from __future__ import annotations

from pydantic import BaseModel


class WebhookEvent(BaseModel):
    delivery_id: str
    action: str
    pr_number: int
    repo: str
    commit_sha: str
    sender: str
    base_branch: str
    head_branch: str
