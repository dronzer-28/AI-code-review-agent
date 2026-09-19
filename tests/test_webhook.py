"""Tests for webhook validation, parsing, and the webhook endpoint."""
from __future__ import annotations

import hashlib
import hmac
import json

import pytest

from code_review_agent.core.exceptions import WebhookValidationError
from code_review_agent.webhook_receiver.parser import parse_pr_webhook
from code_review_agent.webhook_receiver.validator import verify_signature


# ---------------------------------------------------------------------------
# Signature verification
# ---------------------------------------------------------------------------

SECRET = "test-secret"


def _sign(payload: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()


class TestVerifySignature:
    def test_valid_signature(self):
        body = b'{"action":"opened"}'
        sig = _sign(body)
        verify_signature(body, sig, SECRET)

    def test_missing_signature_raises(self):
        with pytest.raises(WebhookValidationError, match="Missing"):
            verify_signature(b"data", None, SECRET)

    def test_empty_signature_raises(self):
        with pytest.raises(WebhookValidationError, match="Missing"):
            verify_signature(b"data", "", SECRET)

    def test_invalid_format_raises(self):
        with pytest.raises(WebhookValidationError, match="Invalid signature format"):
            verify_signature(b"data", "md5=abc", SECRET)

    def test_wrong_secret_raises(self):
        body = b'{"action":"opened"}'
        sig = _sign(body, "wrong-secret")
        with pytest.raises(WebhookValidationError, match="mismatch"):
            verify_signature(body, sig, SECRET)

    def test_tampered_body_raises(self):
        body = b'{"action":"opened"}'
        sig = _sign(body)
        with pytest.raises(WebhookValidationError, match="mismatch"):
            verify_signature(b'{"action":"tampered"}', sig, SECRET)


# ---------------------------------------------------------------------------
# Payload parsing
# ---------------------------------------------------------------------------

def _make_pr_payload(action: str = "opened") -> dict:
    return {
        "action": action,
        "pull_request": {
            "number": 42,
            "head": {"sha": "abc123", "ref": "feature-branch"},
            "base": {"ref": "main"},
        },
        "repository": {"full_name": "owner/repo"},
        "sender": {"login": "contributor"},
    }


class TestParsePRWebhook:
    def test_opened_action(self):
        event = parse_pr_webhook("d-1", _make_pr_payload("opened"))
        assert event is not None
        assert event.pr_number == 42
        assert event.repo == "owner/repo"
        assert event.commit_sha == "abc123"
        assert event.action == "opened"

    def test_synchronize_action(self):
        event = parse_pr_webhook("d-2", _make_pr_payload("synchronize"))
        assert event is not None
        assert event.action == "synchronize"

    def test_reopened_action(self):
        event = parse_pr_webhook("d-3", _make_pr_payload("reopened"))
        assert event is not None

    def test_closed_action_ignored(self):
        event = parse_pr_webhook("d-4", _make_pr_payload("closed"))
        assert event is None

    def test_labeled_action_ignored(self):
        event = parse_pr_webhook("d-5", _make_pr_payload("labeled"))
        assert event is None

    def test_delivery_id_preserved(self):
        event = parse_pr_webhook("my-delivery-id", _make_pr_payload())
        assert event is not None
        assert event.delivery_id == "my-delivery-id"

    def test_sender_extracted(self):
        event = parse_pr_webhook("d-6", _make_pr_payload())
        assert event is not None
        assert event.sender == "contributor"

    def test_branches_extracted(self):
        event = parse_pr_webhook("d-7", _make_pr_payload())
        assert event is not None
        assert event.base_branch == "main"
        assert event.head_branch == "feature-branch"


# ---------------------------------------------------------------------------
# FastAPI endpoint integration test
# ---------------------------------------------------------------------------

class TestWebhookEndpoint:
    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient

        # Import with fresh module to avoid lifespan issues
        from code_review_agent.app import create_app

        app = create_app()
        return TestClient(app, raise_server_exceptions=False)

    def test_health_check(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_non_pr_event_ignored(self, client):
        resp = client.post(
            "/webhook/github",
            content=b"{}",
            headers={"X-GitHub-Event": "push", "X-GitHub-Delivery": "d-1"},
        )
        assert resp.status_code == 200
        assert resp.text == "ignored"

    def test_unhandled_pr_action_returns_action_ignored(self, client):
        payload = _make_pr_payload("closed")
        body = json.dumps(payload).encode()
        resp = client.post(
            "/webhook/github",
            content=body,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": "d-2",
                "Content-Type": "application/json",
            },
        )
        assert resp.status_code == 200
        assert resp.text == "action_ignored"

    def test_valid_pr_webhook_accepted(self, client):
        payload = _make_pr_payload("opened")
        body = json.dumps(payload).encode()
        resp = client.post(
            "/webhook/github",
            content=body,
            headers={
                "X-GitHub-Event": "pull_request",
                "X-GitHub-Delivery": "d-3",
                "Content-Type": "application/json",
            },
        )
        assert resp.status_code == 202
        assert resp.text == "accepted"
