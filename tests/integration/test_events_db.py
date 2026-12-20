"""Integration test: events → agent_events hypertable.

Requires: Postgres running on localhost:5433 (Docker).
Run:  .venv/bin/python -m pytest tests/integration/test_events_db.py -v
"""
from __future__ import annotations

import pytest

DB_URL = "postgresql://review_agent:review_agent@localhost:5433/review_agent"


@pytest.fixture
async def _events_db():
    from code_review_agent.observability import events
    await events.init_events_db(DB_URL)
    pool = events.get_events_pool()
    await pool.execute("DELETE FROM agent_events WHERE review_id LIKE 'test-%'")
    yield
    await pool.execute("DELETE FROM agent_events WHERE review_id LIKE 'test-%'")
    await events.close_events_db()


class TestEmitAndTrace:
    @pytest.mark.asyncio
    async def test_basic_event(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event, get_trace
        await emit_agent_event("test.event", review_id="test-1")
        trace = await get_trace("test-1")
        assert len(trace) == 1
        assert trace[0]["event_type"] == "test.event"
        assert trace[0]["review_id"] == "test-1"

    @pytest.mark.asyncio
    async def test_event_with_agent_type(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event, get_trace
        await emit_agent_event("llm.call", agent_type="security", review_id="test-2")
        trace = await get_trace("test-2")
        assert trace[0]["agent_type"] == "security"

    @pytest.mark.asyncio
    async def test_event_with_metrics(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event, get_trace
        await emit_agent_event(
            "llm.call", review_id="test-3",
            tokens_in=100, tokens_out=50, cost_usd=0.003, duration_ms=1200,
        )
        e = (await get_trace("test-3"))[0]
        assert e["tokens_in"] == 100
        assert e["tokens_out"] == 50
        assert e["cost_usd"] == pytest.approx(0.003)
        assert e["duration_ms"] == 1200

    @pytest.mark.asyncio
    async def test_multiple_events_form_trace(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event, get_trace
        for i in range(5):
            await emit_agent_event(f"step.{i}", review_id="test-4")
        trace = await get_trace("test-4")
        assert len(trace) == 5

    @pytest.mark.asyncio
    async def test_traces_isolated_by_review(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event, get_trace
        await emit_agent_event("a", review_id="test-5a")
        await emit_agent_event("b", review_id="test-5b")
        assert len(await get_trace("test-5a")) == 1
        assert len(await get_trace("test-5b")) == 1


class TestCostRepository:
    @pytest.mark.asyncio
    async def test_daily_spend(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event
        from code_review_agent.economics.cost_repository import CostRepository
        await emit_agent_event("llm.call", cost_usd=1.5, review_id="test-6a")
        await emit_agent_event("llm.call", cost_usd=2.5, review_id="test-6b")
        repo = CostRepository()
        spend = await repo.get_daily_spend()
        assert spend >= 4.0

    @pytest.mark.asyncio
    async def test_review_cost(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event
        from code_review_agent.economics.cost_repository import CostRepository
        await emit_agent_event("llm.call", cost_usd=1.0, agent_type="security", review_id="test-7")
        await emit_agent_event("llm.call", cost_usd=0.5, agent_type="quality", review_id="test-7")
        repo = CostRepository()
        result = await repo.get_review_cost("test-7")
        assert result["total_cost"] == pytest.approx(1.5)
        assert "security" in result["cost_by_agent"]
        assert "quality" in result["cost_by_agent"]


class TestBudgetGuard:
    @pytest.mark.asyncio
    async def test_check_raises_when_over_budget(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event
        from code_review_agent.economics.budget import BudgetGuard
        from code_review_agent.core.exceptions import BudgetExceeded
        await emit_agent_event("llm.call", cost_usd=8.0, review_id="test-8")
        guard = BudgetGuard(daily_limit_usd=10.0)
        with pytest.raises(BudgetExceeded):
            await guard.check(estimated_cost=5.0)


class TestAlerting:
    @pytest.mark.asyncio
    async def test_cost_alert(self, _events_db):
        from code_review_agent.observability.events import emit_agent_event
        from code_review_agent.observability.alerting import check_cost_alert
        for i in range(10):
            await emit_agent_event("llm.call", cost_usd=5.0, review_id=f"test-9-{i}")
        result = await check_cost_alert(daily_limit_usd=50.0)
        assert result["alert"] is True
