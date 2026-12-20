from __future__ import annotations

from ..core.exceptions import BudgetExceeded
from .cost_repository import CostRepository

_repo = CostRepository()


class BudgetGuard:
    def __init__(self, daily_limit_usd: float) -> None:
        self._limit = daily_limit_usd

    async def check(self, estimated_cost: float = 0.0) -> None:
        spent = await _repo.get_daily_spend()
        if spent + estimated_cost > self._limit:
            raise BudgetExceeded(spent=spent + estimated_cost, limit=self._limit)

    async def remaining(self) -> float:
        return max(0.0, self._limit - await _repo.get_daily_spend())
