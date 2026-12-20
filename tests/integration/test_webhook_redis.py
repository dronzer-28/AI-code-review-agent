"""Integration test: webhook → Redis idempotency → ARQ enqueue.

Requires: Redis running on localhost:6379 (Docker).
Run:  .venv/bin/python -m pytest tests/integration/test_webhook_redis.py -v
"""
from __future__ import annotations

import hashlib
import hmac
import json

import pytest
import redis
from starlette.testclient import TestClient

REDIS_URL = "redis://localhost:6379"
WEBHOOK_SECRET = "test-secret"

PR_PAYLOAD = {
    "action": "opened",
    "pull_request": {
        "number": 42,
        "head": {"sha": "abc123def", "ref": "feature-branch"},
        "base": {"ref": "main"},
    },
    "repository": {"full_name": "dronzer-28/httpx"},
    "sender": {"login": "dronzer-28"},
}


def _sign(body: bytes, secret: str) -> str:
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return f"sha256={sig}"


@pytest.fixture
def r():
    c = redis.from_url(REDIS_URL, decode_responses=True)
    c.ping()
    yield c
    c.close()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("REDIS_URL", REDIS_URL)
    monkeypatch.setenv("GITHUB_WEBHOOK_SECRET", WEBHOOK_SECRET)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    from src.code_review_agent.app import create_app
    app = create_app()

    with TestClient(app) as tc:
        yield tc


def test_bad_signature_rejected(client):
    body = json.dumps(PR_PAYLOAD).encode()
    resp = client.post(
        "/webhook/github",
        content=body,
        headers={
            "X-GitHub-Event": "pull_request",
            "X-GitHub-Delivery": "bad-sig-test",
            "X-Hub-Signature-256": "sha256=wrong",
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 401


def test_webhook_accepted_and_idempotent(client, r):
    delivery_id = "integration-test-002"
    idem_key = f"review-agent:idem:{delivery_id}"

    r.delete(idem_key)
    # Clear any prior jobs from queue
    queue_size_before = r.zcard("arq:queue")

    body = json.dumps(PR_PAYLOAD).encode()
    sig = _sign(body, WEBHOOK_SECRET)
    headers = {
        "X-GitHub-Event": "pull_request",
        "X-GitHub-Delivery": delivery_id,
        "X-Hub-Signature-256": sig,
        "Content-Type": "application/json",
    }

    # 1. Webhook accepted
    resp = client.post("/webhook/github", content=body, headers=headers)
    assert resp.status_code == 202
    assert resp.text == "accepted"

    # 2. Idempotency key set in Redis with ~24h TTL
    assert r.exists(idem_key)
    ttl = r.ttl(idem_key)
    assert 86000 < ttl <= 86400

    # 3. Job enqueued to ARQ queue in Redis
    queue_size_after = r.zcard("arq:queue")
    assert queue_size_after > queue_size_before, "Job was not enqueued to ARQ"

    # 4. Same delivery again → duplicate (idempotency rejects it)
    resp2 = client.post("/webhook/github", content=body, headers=headers)
    assert resp2.status_code == 200
    assert resp2.text == "duplicate"

    # Queue should NOT grow on duplicate
    queue_size_dup = r.zcard("arq:queue")
    assert queue_size_dup == queue_size_after, "Duplicate webhook should not enqueue"

    # Cleanup
    r.delete(idem_key)
