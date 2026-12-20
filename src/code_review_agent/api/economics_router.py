from __future__ import annotations

from fastapi import APIRouter

from ..economics.cost_repository import CostRepository

router = APIRouter(prefix="/economics", tags=["economics"])

_repo = CostRepository()


@router.get("/daily")
async def daily_spend() -> dict:
    spend = await _repo.get_daily_spend()
    return {"date": _today(), "total_cost_usd": spend}


@router.get("/agent/{agent_type}")
async def agent_costs(agent_type: str) -> dict:
    return {"agent_type": agent_type, **await _repo.get_agent_costs(agent_type)}


@router.get("/review/{review_id}")
async def review_cost(review_id: str) -> dict:
    return await _repo.get_review_cost(review_id)


def _today() -> str:
    from datetime import date
    return date.today().isoformat()
