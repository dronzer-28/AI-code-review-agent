"""Tests for the new LangGraph orchestrator."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import pytest

from code_review_agent.agent.aggregator import AggregatedReview
from code_review_agent.agent.base_specialist import SpecialistResult
from code_review_agent.config import Config
from code_review_agent.orchestrator.nodes import (
    aggregate_findings,
    apply_hitl_gate,
    run_specialist,
)
from code_review_agent.orchestrator.state import OrchestratorState, SpecialistInput
from code_review_agent.output.schema import Finding


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def config() -> Config:
    cfg = Config()
    cfg.specialists = {
        "security": True,
        "quality": True,
        "tests": True,
        "docs": False,
        "performance": True,
    }
    cfg.max_findings_per_review = 15
    cfg.max_findings_per_specialist = 5
    cfg.specialist_max_iterations = 6
    cfg.confidence_threshold = 0.7
    return cfg


@pytest.fixture
def sample_diff() -> str:
    return """+++ app.py
@@ -1,10 +1,10 @@
 import os
-API_KEY = "hardcoded_secret"
+API_KEY = os.getenv("API_KEY")

 def calculate():
     result = 1 / 0
     return result
"""


@pytest.fixture
def valid_lines() -> dict[str, list[int]]:
    return {"app.py": [1, 2, 3, 4, 5, 6]}


@pytest.fixture
def security_finding() -> Finding:
    return Finding(
        agent_type="security",
        file="app.py",
        line_start=2,
        severity="critical",
        category="security",
        summary="Hardcoded API key",
        confidence=0.95,
    )


@pytest.fixture
def quality_finding() -> Finding:
    return Finding(
        agent_type="quality",
        file="app.py",
        line_start=5,
        severity="warning",
        category="bug",
        summary="Division by zero risk",
        confidence=0.85,
    )


@pytest.fixture
def performance_finding() -> Finding:
    return Finding(
        agent_type="performance",
        file="app.py",
        line_start=4,
        severity="suggestion",
        category="performance",
        summary="Inefficient calculation pattern",
        confidence=0.75,
    )


# ---------------------------------------------------------------------------
# run_specialist node tests
# ---------------------------------------------------------------------------


class TestRunSpecialist:
    def test_calls_specialist_and_returns_result(self, config, sample_diff, valid_lines):
        expected = SpecialistResult(agent_type="security", status="success", findings=[])

        with patch("code_review_agent.orchestrator.nodes.SPECIALIST_CLASSES") as mock_classes:
            mock_cls = mock_classes.__getitem__.return_value
            mock_agent = mock_cls.return_value
            mock_agent.run.return_value = expected

            inp = SpecialistInput(
                specialist_name="security",
                review_id="rev-1",
                diff=sample_diff,
                valid_lines=valid_lines,
                rules=[],
                repo_root=str(Path(".")),
                config_dict=asdict(config),
            )
            result = run_specialist(inp)

        assert len(result["specialist_results"]) == 1
        assert result["specialist_results"][0].status == "success"

    def test_exception_returns_error_result(self, config, sample_diff, valid_lines):
        with patch("code_review_agent.orchestrator.nodes.SPECIALIST_CLASSES") as mock_classes:
            mock_cls = mock_classes.__getitem__.return_value
            mock_cls.return_value.run.side_effect = RuntimeError("boom")

            inp = SpecialistInput(
                specialist_name="security",
                review_id="rev-1",
                diff=sample_diff,
                valid_lines=valid_lines,
                rules=[],
                repo_root=str(Path(".")),
                config_dict=asdict(config),
            )
            result = run_specialist(inp)

        assert result["specialist_results"][0].status == "error"
        assert "boom" in result["specialist_results"][0].error


# ---------------------------------------------------------------------------
# aggregate_findings node tests
# ---------------------------------------------------------------------------


class TestAggregateFindings:
    def test_aggregates_results(self, security_finding, quality_finding, config):
        state: OrchestratorState = {
            "specialist_results": [
                SpecialistResult(agent_type="security", status="success", findings=[security_finding]),
                SpecialistResult(agent_type="quality", status="success", findings=[quality_finding]),
            ],
            "config_dict": asdict(config),
        }
        result = aggregate_findings(state)
        assert len(result["findings"]) == 2
        assert result["overall_confidence"] > 0
        assert isinstance(result["specialist_statuses"], dict)

    def test_empty_results(self, config):
        state: OrchestratorState = {
            "specialist_results": [],
            "config_dict": asdict(config),
        }
        result = aggregate_findings(state)
        assert result["findings"] == []
        assert result["overall_confidence"] == 0.0

    def test_max_total_respected(self, config):
        config.max_findings_per_review = 2
        findings = [
            Finding(
                agent_type="security",
                file=f"file_{i}.py",
                line_start=i,
                severity="warning",
                category="bug",
                summary=f"Issue {i}",
                confidence=0.8,
            )
            for i in range(1, 11)
        ]
        state: OrchestratorState = {
            "specialist_results": [
                SpecialistResult(agent_type="security", status="success", findings=findings),
            ],
            "config_dict": asdict(config),
        }
        result = aggregate_findings(state)
        assert len(result["findings"]) <= 2

    def test_severity_ordering(self, config):
        findings = [
            Finding(agent_type="security", file="a.py", line_start=1, severity="suggestion",
                    category="other", summary="Low", confidence=0.7),
            Finding(agent_type="security", file="a.py", line_start=3, severity="critical",
                    category="security", summary="High", confidence=0.9),
            Finding(agent_type="security", file="a.py", line_start=2, severity="warning",
                    category="bug", summary="Mid", confidence=0.8),
        ]
        state: OrchestratorState = {
            "specialist_results": [
                SpecialistResult(agent_type="security", status="success", findings=findings),
            ],
            "config_dict": asdict(config),
        }
        result = aggregate_findings(state)
        severities = [f.severity for f in result["findings"]]
        assert severities == ["critical", "warning", "suggestion"]


# ---------------------------------------------------------------------------
# apply_hitl_gate node tests
# ---------------------------------------------------------------------------


class TestApplyHITLGate:
    def test_high_confidence_no_critical_auto_completes(self, config):
        state: OrchestratorState = {
            "overall_confidence": 0.9,
            "findings": [
                Finding(agent_type="security", file="a.py", line_start=1,
                        severity="warning", category="bug", summary="Minor", confidence=0.9),
            ],
            "config_dict": asdict(config),
        }
        result = apply_hitl_gate(state)
        assert result["hitl_required"] is False
        assert result["status"] == "completed"

    def test_low_confidence_triggers_hitl(self, config):
        state: OrchestratorState = {
            "overall_confidence": 0.4,
            "findings": [
                Finding(agent_type="security", file="a.py", line_start=1,
                        severity="warning", category="bug", summary="Unsure", confidence=0.4),
            ],
            "config_dict": asdict(config),
        }
        result = apply_hitl_gate(state)
        assert result["hitl_required"] is True
        assert result["status"] == "hitl_pending"

    def test_critical_finding_triggers_hitl(self, config):
        state: OrchestratorState = {
            "overall_confidence": 0.95,
            "findings": [
                Finding(agent_type="security", file="a.py", line_start=1,
                        severity="critical", category="security", summary="Critical!", confidence=0.95),
            ],
            "config_dict": asdict(config),
        }
        result = apply_hitl_gate(state)
        assert result["hitl_required"] is True

    def test_no_findings_auto_completes(self, config):
        state: OrchestratorState = {
            "overall_confidence": 0.0,
            "findings": [],
            "config_dict": asdict(config),
        }
        result = apply_hitl_gate(state)
        assert result["hitl_required"] is False

    def test_agreement_between_specialists(self, config):
        shared_security = Finding(
            agent_type="security", file="app.py", line_start=2,
            severity="critical", category="security",
            summary="Hardcoded secret", confidence=0.9,
        )
        shared_quality = Finding(
            agent_type="quality", file="app.py", line_start=2,
            severity="warning", category="bug",
            summary="Hardcoded value", confidence=0.8,
        )
        state: OrchestratorState = {
            "specialist_results": [
                SpecialistResult(agent_type="security", status="success", findings=[shared_security]),
                SpecialistResult(agent_type="quality", status="success", findings=[shared_quality]),
            ],
            "config_dict": asdict(config),
        }
        agg = aggregate_findings(state)
        assert agg["agreement_count"] >= 1
