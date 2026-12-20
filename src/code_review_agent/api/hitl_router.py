"""HITL (Human-in-the-Loop) API router (backed by Postgres)."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import structlog
from fastapi import APIRouter, HTTPException

from ..config import load_config
from ..database import review_store
from ..github_client import GitHubClient
from ..observability.events import get_events_pool
from ..output.formatter import build_summary, conclusion_for
from ..output.schema import Finding
from .schemas import HITLAction, HITLItem

logger = structlog.get_logger()
router = APIRouter(prefix="/hitl", tags=["hitl"])


def _require_db() -> None:
    if get_events_pool() is None:
        raise HTTPException(status_code=503, detail="Database unavailable")


@router.get("/queue")
async def get_queue() -> list[HITLItem]:
    _require_db()
    return [HITLItem(**row) for row in await review_store.list_pending_hitl()]


async def _load_pending(hitl_id: int) -> dict:
    _require_db()
    item = await review_store.get_hitl(hitl_id)
    if item is None:
        raise HTTPException(status_code=404, detail="HITL item not found")
    if item["status"] != "pending":
        raise HTTPException(status_code=409, detail=f"HITL item already {item['status']}")
    return item


def _post_to_github(review: dict) -> None:
    cfg = load_config()
    if not cfg.github_token:
        raise RuntimeError("GITHUB_TOKEN not configured")
    findings = [
        Finding(
            agent_type=f["agent_type"], file=f["file_path"], line_start=f["line_start"],
            line_end=f["line_end"], severity=f["severity"], category=f["category"],
            summary=f["summary"], suggestion=f["suggestion"], confidence=f["confidence"],
            rationale=f["rationale"], agreed_by=list(f["agreed_by"]),
        )
        for f in review["findings"]
    ]
    agg = SimpleNamespace(
        findings=findings,
        overall_confidence=review["overall_confidence"],
        agreement_count=sum(1 for f in findings if f.agreed_by),
        specialist_statuses={},
    )
    summary = build_summary(agg)
    gh = GitHubClient(cfg.github_token, review["repo"])
    gh.post_review(review["pr_number"], review["commit_sha"], findings, summary)
    try:
        gh.set_check(
            review["commit_sha"],
            conclusion=conclusion_for(findings, blocking=cfg.severity_blocking),
            title=f"AI review (approved): {len(findings)} finding(s)",
            summary=summary,
        )
    except Exception as exc:  # check runs need a GitHub App; a PAT gets 403
        logger.warning("hitl.check_run_skipped", error=str(exc))


@router.post("/queue/{hitl_id}/approve")
async def approve(hitl_id: int, action: HITLAction | None = None) -> dict:
    item = await _load_pending(hitl_id)
    review = await review_store.get_review(item["review_id"])
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    try:
        await asyncio.to_thread(_post_to_github, review)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"GitHub post failed: {exc}") from exc
    await review_store.resolve_hitl(hitl_id, item["review_id"], "approved", "approved")
    return {"hitl_id": hitl_id, "status": "approved", "posted": True}


@router.post("/queue/{hitl_id}/reject")
async def reject(hitl_id: int, action: HITLAction | None = None) -> dict:
    item = await _load_pending(hitl_id)
    await review_store.resolve_hitl(hitl_id, item["review_id"], "rejected", "rejected")
    return {"hitl_id": hitl_id, "status": "rejected"}


@router.post("/feedback")
async def submit_feedback(action: HITLAction) -> dict:
    _require_db()
    if action.finding_id is None or action.review_id is None:
        raise HTTPException(status_code=422, detail="finding_id and review_id are required")
    await review_store.add_feedback(
        action.finding_id, action.review_id, action.decision, action.comment, action.reviewer
    )
    return {"status": "recorded", "decision": action.decision}
