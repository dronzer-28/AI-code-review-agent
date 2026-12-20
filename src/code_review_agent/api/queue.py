"""Queue status endpoint."""
from __future__ import annotations

from fastapi import APIRouter

from .schemas import QueueStatus

router = APIRouter(prefix="/queue", tags=["queue"])


@router.get("/status")
async def queue_status() -> QueueStatus:
    return QueueStatus(pending_jobs=0, active_jobs=0)
