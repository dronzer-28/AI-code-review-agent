"""Tests for budget guard and cost repository — no-DB safe defaults."""
from __future__ import annotations

import pytest

from code_review_agent.core.exceptions import BudgetExceeded
from code_review_agent.economics.budget import BudgetGuard
from code_review_agent.economics.cost_repository import CostRepository


class TestBudgetGuard:
    @pytest.mark.asyncio
    async def test_check_passes_when_no_db(self):
        guard = BudgetGuard(daily_limit_usd=10.0)
        await guard.check(estimated_cost=5.0)

    @pytest.mark.asyncio
    async def test_check_raises_when_estimate_exceeds_limit(self):
        guard = BudgetGuard(daily_limit_usd=10.0)
        with pytest.raises(BudgetExceeded):
            await guard.check(estimated_cost=15.0)

    @pytest.mark.asyncio
    async def test_remaining_full_when_no_db(self):
        guard = BudgetGuard(daily_limit_usd=10.0)
        assert await guard.remaining() == pytest.approx(10.0)

    def test_budget_exceeded_carries_attributes(self):
        try:
            raise BudgetExceeded(spent=10.0, limit=5.0)
        except BudgetExceeded as exc:
            assert exc.spent == pytest.approx(10.0)
            assert exc.limit == pytest.approx(5.0)


class TestCostRepository:
    @pytest.mark.asyncio
    async def test_get_daily_spend_returns_zero_when_no_db(self):
        repo = CostRepository()
        assert await repo.get_daily_spend() == 0.0

    @pytest.mark.asyncio
    async def test_get_agent_costs_returns_empty_when_no_db(self):
        repo = CostRepository()
        result = await repo.get_agent_costs("security")
        assert result["total_cost"] == 0.0
        assert result["event_count"] == 0

    @pytest.mark.asyncio
    async def test_get_review_cost_returns_empty_when_no_db(self):
        repo = CostRepository()
        result = await repo.get_review_cost("rev-1")
        assert result["total_cost"] == 0.0
        assert result["cost_by_agent"] == {}
