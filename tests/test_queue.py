"""Tests for the job queue layer — idempotency and review_job."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from code_review_agent.core.exceptions import IdempotencyDuplicate
from code_review_agent.reliability.idempotency import check_and_set, exists
from code_review_agent.job_queue.arq_worker import review_job


# ---------------------------------------------------------------------------
# Fake Redis for idempotency tests
# ---------------------------------------------------------------------------

class FakeRedis:
    def __init__(self):
        self._store: dict[str, str] = {}

    async def set(self, key, value, *, nx=False, ex=None):
        if nx and key in self._store:
            return None
        self._store[key] = value
        return True

    async def exists(self, key):
        return 1 if key in self._store else 0


# ---------------------------------------------------------------------------
# Idempotency tests
# ---------------------------------------------------------------------------

class TestIdempotency:
    @pytest.mark.asyncio
    async def test_first_delivery_succeeds(self):
        redis = FakeRedis()
        await check_and_set(redis, "delivery-1")
        assert await exists(redis, "delivery-1")

    @pytest.mark.asyncio
    async def test_duplicate_delivery_raises(self):
        redis = FakeRedis()
        await check_and_set(redis, "delivery-2")
        with pytest.raises(IdempotencyDuplicate) as exc_info:
            await check_and_set(redis, "delivery-2")
        assert exc_info.value.delivery_id == "delivery-2"

    @pytest.mark.asyncio
    async def test_different_deliveries_independent(self):
        redis = FakeRedis()
        await check_and_set(redis, "a")
        await check_and_set(redis, "b")
        assert await exists(redis, "a")
        assert await exists(redis, "b")

    @pytest.mark.asyncio
    async def test_exists_returns_false_for_unknown(self):
        redis = FakeRedis()
        assert not await exists(redis, "nonexistent")


# ---------------------------------------------------------------------------
# review_job tests
# ---------------------------------------------------------------------------

class TestReviewJob:
    @pytest.mark.asyncio
    async def test_no_engine_returns_skipped(self):
        ctx: dict = {}
        result = await review_job(ctx, "rev-1", {"pr": 42})
        assert result["status"] == "skipped"

    @pytest.mark.asyncio
    async def test_with_engine_calls_run(self):
        engine = AsyncMock()
        engine.run.return_value = {"review_id": "rev-1", "status": "completed"}
        ctx = {"workflow_engine": engine}

        result = await review_job(ctx, "rev-1", {"pr": 42})
        engine.run.assert_awaited_once_with("rev-1", {"pr": 42})
        assert result["status"] == "completed"

    @pytest.mark.asyncio
    async def test_engine_exception_propagates(self):
        engine = AsyncMock()
        engine.run.side_effect = RuntimeError("boom")
        ctx = {"workflow_engine": engine}

        with pytest.raises(RuntimeError, match="boom"):
            await review_job(ctx, "rev-1", {"pr": 42})
