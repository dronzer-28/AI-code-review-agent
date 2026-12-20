"""Tests for the database repository layer using async SQLite."""
from __future__ import annotations

import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from code_review_agent.database.models import (
    Base,
    FindingRecord,
    HITLFeedback,
    HITLReview,
    PRReviewRecord,
)
from code_review_agent.database.repository import (
    FindingRepository,
    HITLRepository,
    ReviewRepository,
)


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    # Only create tables that work with SQLite (exclude AgentEvent which uses JSONB)
    tables = [
        PRReviewRecord.__table__,
        FindingRecord.__table__,
        HITLReview.__table__,
        HITLFeedback.__table__,
    ]

    async with engine.begin() as conn:
        await conn.run_sync(lambda sync_conn: Base.metadata.create_all(sync_conn, tables=tables))

    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as sess:
        yield sess

    async with engine.begin() as conn:
        await conn.run_sync(lambda sync_conn: Base.metadata.drop_all(sync_conn, tables=tables))
    await engine.dispose()


def _make_review(review_id: str = "rev-1", pr_number: int = 42) -> PRReviewRecord:
    return PRReviewRecord(
        review_id=review_id,
        pr_number=pr_number,
        repo="owner/repo",
        status="queued",
        commit_sha="abc123",
    )


def _make_finding(review_id: str = "rev-1") -> FindingRecord:
    return FindingRecord(
        review_id=review_id,
        agent_type="security",
        file_path="app.py",
        line_start=10,
        severity="critical",
        category="security",
        summary="Hardcoded API key",
        confidence=0.95,
    )


# ---------------------------------------------------------------------------
# ReviewRepository tests
# ---------------------------------------------------------------------------


class TestReviewRepository:
    @pytest.mark.asyncio
    async def test_create_and_get(self, session: AsyncSession):
        repo = ReviewRepository(session)
        review = _make_review()
        await repo.create(review)
        await session.commit()

        fetched = await repo.get("rev-1")
        assert fetched is not None
        assert fetched.review_id == "rev-1"
        assert fetched.pr_number == 42
        assert fetched.status == "queued"

    @pytest.mark.asyncio
    async def test_get_nonexistent_returns_none(self, session: AsyncSession):
        repo = ReviewRepository(session)
        assert await repo.get("nonexistent") is None

    @pytest.mark.asyncio
    async def test_update_status(self, session: AsyncSession):
        repo = ReviewRepository(session)
        await repo.create(_make_review())
        await session.commit()

        await repo.update_status("rev-1", "in_progress")
        await session.commit()

        fetched = await repo.get("rev-1")
        assert fetched is not None
        assert fetched.status == "in_progress"

    @pytest.mark.asyncio
    async def test_update_results(self, session: AsyncSession):
        repo = ReviewRepository(session)
        await repo.create(_make_review())
        await session.commit()

        await repo.update_results(
            "rev-1",
            total_findings=5,
            overall_confidence=0.87,
            cost_usd=0.12,
            duration_seconds=3.5,
        )
        await session.commit()

        fetched = await repo.get("rev-1")
        assert fetched is not None
        assert fetched.total_findings == 5
        assert abs(fetched.overall_confidence - 0.87) < 1e-9

    @pytest.mark.asyncio
    async def test_list_reviews(self, session: AsyncSession):
        repo = ReviewRepository(session)
        await repo.create(_make_review("rev-1", 1))
        await repo.create(_make_review("rev-2", 2))
        await repo.create(_make_review("rev-3", 3))
        await session.commit()

        reviews = await repo.list_reviews()
        assert len(reviews) == 3

    @pytest.mark.asyncio
    async def test_list_reviews_with_repo_filter(self, session: AsyncSession):
        repo = ReviewRepository(session)
        r1 = _make_review("rev-1")
        r1.repo = "org/alpha"
        r2 = _make_review("rev-2")
        r2.repo = "org/beta"
        await repo.create(r1)
        await repo.create(r2)
        await session.commit()

        results = await repo.list_reviews(repo="org/alpha")
        assert len(results) == 1
        assert results[0].repo == "org/alpha"

    @pytest.mark.asyncio
    async def test_list_reviews_pagination(self, session: AsyncSession):
        repo = ReviewRepository(session)
        for i in range(5):
            await repo.create(_make_review(f"rev-{i}", i))
        await session.commit()

        page = await repo.list_reviews(limit=2, offset=2)
        assert len(page) == 2


# ---------------------------------------------------------------------------
# FindingRepository tests
# ---------------------------------------------------------------------------


class TestFindingRepository:
    @pytest.mark.asyncio
    async def test_bulk_insert_and_get_by_review(self, session: AsyncSession):
        review_repo = ReviewRepository(session)
        await review_repo.create(_make_review())
        await session.commit()

        finding_repo = FindingRepository(session)
        findings = [_make_finding(), _make_finding()]
        findings[1].file_path = "utils.py"
        findings[1].line_start = 20
        await finding_repo.bulk_insert(findings)
        await session.commit()

        fetched = await finding_repo.get_by_review("rev-1")
        assert len(fetched) == 2

    @pytest.mark.asyncio
    async def test_get_by_review_empty(self, session: AsyncSession):
        review_repo = ReviewRepository(session)
        await review_repo.create(_make_review())
        await session.commit()

        finding_repo = FindingRepository(session)
        fetched = await finding_repo.get_by_review("rev-1")
        assert fetched == []


# ---------------------------------------------------------------------------
# HITLRepository tests
# ---------------------------------------------------------------------------


class TestHITLRepository:
    @pytest.mark.asyncio
    async def test_create_and_get_pending(self, session: AsyncSession):
        review_repo = ReviewRepository(session)
        await review_repo.create(_make_review())
        await session.commit()

        hitl_repo = HITLRepository(session)
        hitl = HITLReview(review_id="rev-1", status="pending", reason="low confidence")
        await hitl_repo.create(hitl)
        await session.commit()

        pending = await hitl_repo.get_pending()
        assert len(pending) == 1
        assert pending[0].reason == "low confidence"

    @pytest.mark.asyncio
    async def test_resolve(self, session: AsyncSession):
        review_repo = ReviewRepository(session)
        await review_repo.create(_make_review())
        await session.commit()

        hitl_repo = HITLRepository(session)
        hitl = HITLReview(review_id="rev-1", status="pending")
        await hitl_repo.create(hitl)
        await session.commit()

        await hitl_repo.resolve(hitl.id, "approved")
        await session.commit()

        pending = await hitl_repo.get_pending()
        assert len(pending) == 0

    @pytest.mark.asyncio
    async def test_add_feedback(self, session: AsyncSession):
        review_repo = ReviewRepository(session)
        await review_repo.create(_make_review())

        finding_repo = FindingRepository(session)
        finding = _make_finding()
        await finding_repo.bulk_insert([finding])
        await session.commit()

        hitl_repo = HITLRepository(session)
        fb = HITLFeedback(
            finding_id=finding.id,
            review_id="rev-1",
            decision="approve",
            comment="Looks correct",
            reviewer="human@example.com",
        )
        await hitl_repo.add_feedback(fb)
        await session.commit()
        assert fb.id is not None
