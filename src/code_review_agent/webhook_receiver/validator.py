"""HMAC-SHA256 signature verification for GitHub webhooks."""
from __future__ import annotations

import hashlib
import hmac

from ..core.exceptions import WebhookValidationError


def verify_signature(payload: bytes, signature: str | None, secret: str) -> None:
    """Verify the X-Hub-Signature-256 header against the raw payload.

    Raises WebhookValidationError on mismatch or missing signature.
    """
    if not signature:
        raise WebhookValidationError("Missing X-Hub-Signature-256 header")

    if not signature.startswith("sha256="):
        raise WebhookValidationError("Invalid signature format")

    expected = hmac.new(
        secret.encode(), payload, hashlib.sha256
    ).hexdigest()
    received = signature.removeprefix("sha256=")

    if not hmac.compare_digest(expected, received):
        raise WebhookValidationError("Signature mismatch")
