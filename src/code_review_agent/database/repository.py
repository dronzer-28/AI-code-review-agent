"""Repository pattern for database access."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .models import FindingRecord, HITLFeedback, HITLReview, PRReviewRecord


class ReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, review: PRReviewRecord) -> PRReviewRecord:
        self.session.add(review)
        await self.session.flush()
        return review

    async def get(self, review_id: str) -> PRReviewRecord | None:
        return await self.session.get(PRReviewRecord, review_id)

    async def update_status(self, review_id: str, status: str) -> None:
        await self.session.execute(
            update(PRReviewRecord)
            .where(PRReviewRecord.review_id == review_id)
            .values(status=status, updated_at=datetime.now(timezone.utc))
        )

    async def update_results(
        self,
        review_id: str,
        *,
        total_findings: int,
        overall_confidence: float,
        cost_usd: float,
        duration_seconds: float,
    ) -> None:
        await self.session.execute(
            update(PRReviewRecord)
            .where(PRReviewRecord.review_id == review_id)
            .values(
                total_findings=total_findings,
                overall_confidence=overall_confidence,
                cost_usd=cost_usd,
                duration_seconds=duration_seconds,
                updated_at=datetime.now(timezone.utc),
            )
        )

    async def list_reviews(
        self, repo: str | None = None, limit: int = 50, offset: int = 0
    ) -> list[PRReviewRecord]:
        stmt = select(PRReviewRecord).order_by(PRReviewRecord.created_at.desc())
        if repo is not None:
            stmt = stmt.where(PRReviewRecord.repo == repo)
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class FindingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def bulk_insert(self, findings: list[FindingRecord]) -> list[FindingRecord]:
        self.session.add_all(findings)
        await self.session.flush()
        return findings

    async def get_by_review(self, review_id: str) -> list[FindingRecord]:
        stmt = (
            select(FindingRecord)
            .where(FindingRecord.review_id == review_id)
            .order_by(FindingRecord.id)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class HITLRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, hitl: HITLReview) -> HITLReview:
        self.session.add(hitl)
        await self.session.flush()
        return hitl

    async def get_pending(self, limit: int = 50) -> list[HITLReview]:
        stmt = (
            select(HITLReview)
            .where(HITLReview.status == "pending")
            .order_by(HITLReview.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def resolve(self, hitl_id: int, status: str) -> None:
        await self.session.execute(
            update(HITLReview)
            .where(HITLReview.id == hitl_id)
            .values(status=status, resolved_at=datetime.now(timezone.utc))
        )

    async def add_feedback(self, feedback: HITLFeedback) -> HITLFeedback:
        self.session.add(feedback)
        await self.session.flush()
        return feedback
