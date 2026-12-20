"""Reviews API router — list, detail, trace (backed by Postgres)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..database import review_store
from ..observability.events import get_events_pool, get_trace

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _require_db() -> None:
    if get_events_pool() is None:
        raise HTTPException(status_code=503, detail="Database unavailable")


@router.get("")
async def list_reviews(repo: str | None = None, limit: int = 50, offset: int = 0) -> list[dict]:
    _require_db()
    return await review_store.list_reviews(repo, limit, offset)


@router.get("/{review_id}")
async def get_review(review_id: str) -> dict:
    _require_db()
    review = await review_store.get_review(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.get("/{review_id}/trace")
async def get_review_trace(review_id: str) -> list[dict]:
    _require_db()
    trace = await get_trace(review_id)
    if not trace and await review_store.get_review(review_id) is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return trace
