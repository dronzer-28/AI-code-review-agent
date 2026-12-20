"""Tests for observability: workflow context, audit trail structure, alerting defaults."""
from __future__ import annotations

import pytest

from code_review_agent.observability.workflow_context import (
    get_review_id,
    get_span_id,
    new_span_id,
    set_review_id,
)
from code_review_agent.observability.alerting import check_cost_alert, check_rejection_rate


class TestWorkflowContext:
    def test_set_and_get_review_id(self):
        set_review_id("rev-42")
        assert get_review_id() == "rev-42"

    def test_new_span_id(self):
        sid = new_span_id()
        assert len(sid) == 8
        assert get_span_id() == sid

    def test_span_ids_unique(self):
        ids = {new_span_id() for _ in range(100)}
        assert len(ids) == 100


class TestAlertingDefaults:
    """When no DB is connected, alerting functions return safe defaults."""

    @pytest.mark.asyncio
    async def test_cost_alert_no_db(self):
        result = await check_cost_alert(daily_limit_usd=50.0)
        assert result["alert"] is False
        assert result["total_cost_usd"] == 0.0

    @pytest.mark.asyncio
    async def test_rejection_rate_no_db(self):
        result = await check_rejection_rate()
        assert result["alert"] is False
        assert result["rejection_rate"] == 0.0
