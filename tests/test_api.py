"""Tests for the full API layer — all endpoints (review_store faked, no Postgres needed)."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from code_review_agent.api import hitl_router, reviews
from code_review_agent.app import create_app
from code_review_agent.database import review_store

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class FakeStore:
    def __init__(self) -> None:
        self.reviews: dict[str, dict] = {}
        self.hitl: dict[int, dict] = {}
        self.resolved: list[tuple] = []
        self.feedback: list[tuple] = []

    async def list_reviews(self, repo, limit, offset):
        rows = [r for r in self.reviews.values() if repo is None or r["repo"] == repo]
        return rows[offset : offset + limit]

    async def get_review(self, review_id):
        return self.reviews.get(review_id)

    async def list_pending_hitl(self):
        return [h for h in self.hitl.values() if h["status"] == "pending"]

    async def get_hitl(self, hitl_id):
        return self.hitl.get(hitl_id)

    async def resolve_hitl(self, hitl_id, review_id, hitl_status, review_status):
        self.hitl[hitl_id]["status"] = hitl_status
        self.resolved.append((hitl_id, review_id, hitl_status, review_status))

    async def add_feedback(self, finding_id, review_id, decision, comment, reviewer):
        self.feedback.append((finding_id, review_id, decision))


def _review(review_id: str, repo: str = "org/repo") -> dict:
    return {
        "review_id": review_id, "pr_number": 1, "repo": repo, "status": "completed",
        "total_findings": 0, "overall_confidence": 0.9, "cost_usd": 0.0, "created_at": NOW,
        "commit_sha": "abc", "duration_seconds": 1.0, "updated_at": NOW, "findings": [],
    }


def _hitl(hitl_id: int, review_id: str = "rev-1") -> dict:
    return {"id": hitl_id, "review_id": review_id, "status": "pending", "reason": "x", "created_at": NOW}


@pytest.fixture
def store(monkeypatch) -> FakeStore:
    fake = FakeStore()
    for name in (
        "list_reviews", "get_review", "list_pending_hitl", "get_hitl", "resolve_hitl", "add_feedback",
    ):
        monkeypatch.setattr(review_store, name, getattr(fake, name))
    for module in (reviews, hitl_router):
        monkeypatch.setattr(module, "get_events_pool", lambda: object())
    monkeypatch.setattr(reviews, "get_trace", _no_trace)
    return fake


async def _no_trace(review_id):
    return []


@pytest.fixture
def client():
    return TestClient(create_app(), raise_server_exceptions=False)


class TestHealthEndpoint:
    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}


class TestDatabaseUnavailable:
    def test_reviews_503_without_db(self, client):
        assert client.get("/reviews").status_code == 503

    def test_hitl_503_without_db(self, client):
        assert client.get("/hitl/queue").status_code == 503


class TestReviewsEndpoint:
    def test_list_empty(self, client, store):
        assert client.get("/reviews").json() == []

    def test_list_with_data(self, client, store):
        store.reviews["rev-1"] = _review("rev-1")
        assert len(client.get("/reviews").json()) == 1

    def test_get_detail(self, client, store):
        store.reviews["rev-1"] = _review("rev-1")
        resp = client.get("/reviews/rev-1")
        assert resp.status_code == 200
        assert resp.json()["review_id"] == "rev-1"

    def test_get_not_found(self, client, store):
        assert client.get("/reviews/nonexistent").status_code == 404

    def test_filter_by_repo(self, client, store):
        store.reviews["r1"] = _review("r1", "a/b")
        store.reviews["r2"] = _review("r2", "c/d")
        data = client.get("/reviews?repo=a/b").json()
        assert [r["repo"] for r in data] == ["a/b"]


class TestTraceEndpoint:
    def test_trace_empty_for_known_review(self, client, store):
        store.reviews["rev-1"] = _review("rev-1")
        resp = client.get("/reviews/rev-1/trace")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_trace_not_found(self, client, store):
        assert client.get("/reviews/nonexistent/trace").status_code == 404


class TestHITLEndpoints:
    def test_queue_empty(self, client, store):
        assert client.get("/hitl/queue").json() == []

    def test_queue_with_items(self, client, store):
        store.hitl[1] = _hitl(1)
        assert len(client.get("/hitl/queue").json()) == 1

    def test_approve_posts_to_github_then_resolves(self, client, store, monkeypatch):
        store.hitl[1] = _hitl(1)
        store.reviews["rev-1"] = _review("rev-1")
        posted = []
        monkeypatch.setattr(hitl_router, "_post_to_github", lambda review: posted.append(review))
        resp = client.post("/hitl/queue/1/approve")
        assert resp.status_code == 200
        assert resp.json()["posted"] is True
        assert len(posted) == 1
        assert store.resolved == [(1, "rev-1", "approved", "approved")]

    def test_approve_github_failure_keeps_item_pending(self, client, store, monkeypatch):
        store.hitl[1] = _hitl(1)
        store.reviews["rev-1"] = _review("rev-1")

        def boom(review):
            raise RuntimeError("401")

        monkeypatch.setattr(hitl_router, "_post_to_github", boom)
        assert client.post("/hitl/queue/1/approve").status_code == 502
        assert store.hitl[1]["status"] == "pending"

    def test_reject_does_not_post(self, client, store, monkeypatch):
        store.hitl[2] = _hitl(2, "rev-2")
        monkeypatch.setattr(hitl_router, "_post_to_github", lambda r: pytest.fail("must not post"))
        resp = client.post("/hitl/queue/2/reject")
        assert resp.json()["status"] == "rejected"
        assert store.resolved == [(2, "rev-2", "rejected", "rejected")]

    def test_approve_not_found(self, client, store):
        assert client.post("/hitl/queue/999/approve").status_code == 404

    def test_double_resolve_conflicts(self, client, store):
        store.hitl[3] = {**_hitl(3), "status": "rejected"}
        assert client.post("/hitl/queue/3/reject").status_code == 409

    def test_feedback_recorded(self, client, store):
        resp = client.post(
            "/hitl/feedback",
            json={"decision": "accept", "finding_id": 5, "review_id": "rev-1"},
        )
        assert resp.status_code == 200
        assert store.feedback == [(5, "rev-1", "accept")]

    def test_feedback_requires_ids(self, client, store):
        assert client.post("/hitl/feedback", json={"decision": "accept"}).status_code == 422


class TestQueueEndpoint:
    def test_queue_status(self, client):
        resp = client.get("/queue/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "pending_jobs" in data
        assert "active_jobs" in data


class TestEconomicsEndpoints:
    def test_daily(self, client):
        assert client.get("/economics/daily").status_code == 200

    def test_agent(self, client):
        assert client.get("/economics/agent/security").status_code == 200

    def test_review(self, client):
        assert client.get("/economics/review/rev-1").status_code == 200
