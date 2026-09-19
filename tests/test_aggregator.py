"""Tests for the aggregator module."""
from __future__ import annotations

import pytest

from code_review_agent.agent.aggregator import (
    SEVERITY_ORDER,
    AggregatedReview,
    _deduplicate_with_agreement,
    aggregate,
)
from code_review_agent.agent.base_specialist import SpecialistResult
from code_review_agent.output.schema import Finding


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_finding(
    agent_type: str = "security",
    file: str = "app.py",
    line_start: int = 10,
    severity: str = "critical",
    category: str = "security",
    summary: str = "Hardcoded API key",
    confidence: float = 0.95,
    suggestion: str | None = None,
    rationale: str | None = None,
    line_end: int | None = None,
) -> Finding:
    return Finding(
        agent_type=agent_type,
        file=file,
        line_start=line_start,
        line_end=line_end,
        severity=severity,
        category=category,
        summary=summary,
        confidence=confidence,
        suggestion=suggestion,
        rationale=rationale,
    )


def make_specialist(
    agent_type: str = "security",
    status: str = "success",
    findings: list[Finding] | None = None,
    error: str | None = None,
) -> SpecialistResult:
    return SpecialistResult(
        agent_type=agent_type,
        status=status,
        findings=findings or [],
        error=error,
    )


# ---------------------------------------------------------------------------
# TestAggregate — top-level aggregate() function
# ---------------------------------------------------------------------------

class TestAggregate:
    """Tests for the aggregate() function."""

    def test_returns_aggregated_review_dataclass(self):
        """aggregate() always returns an AggregatedReview instance."""
        result = aggregate([])
        assert isinstance(result, AggregatedReview)

    def test_empty_results_list(self):
        """Empty specialist list produces zero findings and zero confidence."""
        result = aggregate([])
        assert result.findings == []
        assert result.specialist_statuses == {}
        assert result.overall_confidence == 0.0
        assert result.agreement_count == 0

    def test_single_specialist_findings_all_included(self):
        """All findings from a single successful specialist are included."""
        findings = [
            make_finding(line_start=1, severity="critical", summary="Issue A"),
            make_finding(line_start=2, severity="warning", summary="Issue B"),
        ]
        result = aggregate([make_specialist(findings=findings)])
        assert len(result.findings) == 2

    def test_multiple_specialists_findings_combined(self):
        """Findings from multiple specialists without overlap are all present."""
        sec = make_specialist(
            agent_type="security",
            findings=[make_finding(agent_type="security", line_start=10, summary="SQL injection")],
        )
        qual = make_specialist(
            agent_type="quality",
            findings=[make_finding(agent_type="quality", file="utils.py", line_start=5,
                                   category="bug", summary="Null dereference", confidence=0.8)],
        )
        result = aggregate([sec, qual])
        assert len(result.findings) == 2

    def test_specialist_statuses_tracked_for_success(self):
        """specialist_statuses records 'success' for each successful specialist."""
        result = aggregate([
            make_specialist(agent_type="security", status="success"),
            make_specialist(agent_type="quality", status="success"),
        ])
        assert result.specialist_statuses == {"security": "success", "quality": "success"}

    def test_specialist_statuses_tracked_for_errors(self):
        """specialist_statuses records 'error' for failed specialists."""
        result = aggregate([
            make_specialist(agent_type="security", status="success"),
            make_specialist(agent_type="quality", status="error", error="LLM timeout"),
        ])
        assert result.specialist_statuses["security"] == "success"
        assert result.specialist_statuses["quality"] == "error"

    def test_error_specialist_with_no_findings_does_not_crash(self):
        """A specialist with status 'error' and no findings is handled gracefully."""
        result = aggregate([
            make_specialist(agent_type="tests", status="error", error="connection refused"),
        ])
        assert result.findings == []
        assert result.specialist_statuses == {"tests": "error"}

    # ------------------------------------------------------------------
    # Severity sorting
    # ------------------------------------------------------------------

    def test_severity_sorting_critical_first(self):
        """Findings are returned with critical before warning before suggestion."""
        findings = [
            make_finding(line_start=1, severity="suggestion", summary="Nit A", confidence=0.9),
            make_finding(line_start=2, severity="critical", summary="Critical B", confidence=0.9),
            make_finding(line_start=3, severity="warning", summary="Warning C", confidence=0.9),
        ]
        result = aggregate([make_specialist(findings=findings)])
        severities = [f.severity for f in result.findings]
        assert severities == ["critical", "warning", "suggestion"]

    def test_same_severity_sorted_by_confidence_descending(self):
        """Within the same severity, higher-confidence findings come first."""
        findings = [
            make_finding(line_start=1, severity="warning", summary="Low conf", confidence=0.5),
            make_finding(line_start=2, severity="warning", summary="High conf", confidence=0.95),
            make_finding(line_start=3, severity="warning", summary="Mid conf", confidence=0.75),
        ]
        result = aggregate([make_specialist(findings=findings)])
        confidences = [f.confidence for f in result.findings]
        assert confidences == sorted(confidences, reverse=True)

    # ------------------------------------------------------------------
    # max_total cap
    # ------------------------------------------------------------------

    def test_max_total_caps_output(self):
        """Findings are capped at max_total."""
        findings = [
            make_finding(line_start=i, summary=f"Issue {i}", severity="warning", confidence=0.8)
            for i in range(1, 21)
        ]
        result = aggregate([make_specialist(findings=findings)], max_total=5)
        assert len(result.findings) == 5

    def test_max_total_zero_returns_empty(self):
        """max_total=0 returns no findings."""
        findings = [make_finding(line_start=1, summary="Issue")]
        result = aggregate([make_specialist(findings=findings)], max_total=0)
        assert result.findings == []

    def test_max_total_applied_after_dedup(self):
        """Capping is applied after deduplication, not before."""
        # Two specialists flag the same line — dedup leaves 1, then cap at 2
        shared = make_finding(agent_type="security", line_start=10, summary="Shared", confidence=0.9)
        other_a = make_finding(agent_type="security", file="b.py", line_start=20,
                               summary="Other A", severity="warning", confidence=0.7)
        other_b = make_finding(agent_type="quality", file="c.py", line_start=30,
                               summary="Other B", severity="suggestion", confidence=0.6)
        sec = make_specialist(agent_type="security", findings=[shared, other_a])
        qual = make_specialist(
            agent_type="quality",
            findings=[
                make_finding(agent_type="quality", line_start=10, summary="Shared", confidence=0.8),
                other_b,
            ],
        )
        result = aggregate([sec, qual], max_total=2)
        # After dedup: 3 unique locations → after cap: 2
        assert len(result.findings) == 2

    # ------------------------------------------------------------------
    # Overall confidence
    # ------------------------------------------------------------------

    def test_overall_confidence_is_mean_of_finding_confidences(self):
        """overall_confidence equals the mean confidence of the retained findings."""
        findings = [
            make_finding(line_start=1, summary="A", confidence=0.8),
            make_finding(line_start=2, summary="B", confidence=0.6),
        ]
        result = aggregate([make_specialist(findings=findings)])
        expected = round((0.8 + 0.6) / 2, 2)
        assert result.overall_confidence == expected

    def test_overall_confidence_zero_when_no_findings(self):
        """overall_confidence is 0.0 when there are no findings."""
        result = aggregate([make_specialist(findings=[])])
        assert result.overall_confidence == 0.0

    def test_overall_confidence_rounded_to_two_decimals(self):
        """overall_confidence is rounded to two decimal places."""
        # 1/3 = 0.333... → 0.33
        findings = [
            make_finding(line_start=i, summary=f"I{i}", confidence=1 / 3)
            for i in range(1, 4)
        ]
        result = aggregate([make_specialist(findings=findings)])
        assert result.overall_confidence == round(1 / 3, 2)

    # ------------------------------------------------------------------
    # Agreement count tracking
    # ------------------------------------------------------------------

    def test_agreement_count_zero_with_no_overlaps(self):
        """agreement_count is 0 when no two agents flag the same file+line."""
        sec = make_specialist(
            agent_type="security",
            findings=[make_finding(agent_type="security", line_start=1, summary="A")],
        )
        qual = make_specialist(
            agent_type="quality",
            findings=[make_finding(agent_type="quality", line_start=2, summary="B")],
        )
        result = aggregate([sec, qual])
        assert result.agreement_count == 0

    def test_agreement_count_increments_per_shared_location(self):
        """agreement_count equals the number of distinct file+line locations shared by 2+ agents."""
        # Both agents flag line 10 and line 20 → agreement_count == 2
        sec_findings = [
            make_finding(agent_type="security", line_start=10, summary="X"),
            make_finding(agent_type="security", line_start=20, summary="Y"),
        ]
        qual_findings = [
            make_finding(agent_type="quality", line_start=10, summary="X2"),
            make_finding(agent_type="quality", line_start=20, summary="Y2"),
        ]
        result = aggregate([
            make_specialist(agent_type="security", findings=sec_findings),
            make_specialist(agent_type="quality", findings=qual_findings),
        ])
        assert result.agreement_count == 2

    def test_agreement_count_single_specialist(self):
        """A single specialist cannot produce agreement; agreement_count stays 0."""
        findings = [make_finding(line_start=i, summary=f"I{i}") for i in range(1, 4)]
        result = aggregate([make_specialist(findings=findings)])
        assert result.agreement_count == 0


# ---------------------------------------------------------------------------
# TestDeduplicateWithAgreement — internal dedup helper
# ---------------------------------------------------------------------------

class TestDeduplicateWithAgreement:
    """Tests for _deduplicate_with_agreement()."""

    def test_empty_list(self):
        """Empty input returns empty list and zero agreement count."""
        findings, count = _deduplicate_with_agreement([])
        assert findings == []
        assert count == 0

    def test_single_finding_unchanged(self):
        """A single finding passes through without modification."""
        f = make_finding(line_start=1, summary="Only one")
        findings, count = _deduplicate_with_agreement([f])
        assert len(findings) == 1
        assert count == 0
        assert findings[0].agreed_by == []

    def test_unique_locations_all_preserved(self):
        """Findings at distinct file+line_start locations are all kept."""
        fs = [
            make_finding(line_start=1, summary="A"),
            make_finding(line_start=2, summary="B"),
            make_finding(file="other.py", line_start=1, summary="C"),
        ]
        findings, count = _deduplicate_with_agreement(fs)
        assert len(findings) == 3
        assert count == 0

    # ------------------------------------------------------------------
    # Confidence-aware dedup
    # ------------------------------------------------------------------

    def test_dedup_keeps_highest_confidence_finding(self):
        """When two findings share file+line, the one with higher confidence is kept."""
        low = make_finding(agent_type="quality", line_start=10, summary="Issue", confidence=0.6)
        high = make_finding(agent_type="security", line_start=10, summary="Issue", confidence=0.9)
        findings, _ = _deduplicate_with_agreement([low, high])
        assert len(findings) == 1
        # The winner must have started with 0.9 (before boost)
        assert findings[0].agent_type == "security"

    def test_dedup_discards_lower_confidence_duplicate(self):
        """The lower-confidence finding at the same location is discarded."""
        low = make_finding(agent_type="quality", line_start=5, summary="Dup", confidence=0.4)
        high = make_finding(agent_type="security", line_start=5, summary="Dup", confidence=0.85)
        findings, _ = _deduplicate_with_agreement([low, high])
        assert len(findings) == 1
        assert findings[0].agent_type == "security"

    def test_dedup_key_is_file_and_line_start_only(self):
        """Two findings with the same file+line_start but different summaries are still deduped."""
        a = make_finding(agent_type="security", line_start=20, summary="SQL injection", confidence=0.9)
        b = make_finding(agent_type="quality", line_start=20, summary="Code smell", confidence=0.7)
        findings, count = _deduplicate_with_agreement([a, b])
        # Same file+line → treated as same location; only one survives
        assert len(findings) == 1
        assert count == 1

    def test_different_files_same_line_not_deduped(self):
        """Same line number but different files are NOT considered duplicates."""
        a = make_finding(file="app.py", line_start=10, summary="Issue", confidence=0.9)
        b = make_finding(file="utils.py", line_start=10, summary="Issue", confidence=0.8)
        findings, count = _deduplicate_with_agreement([a, b])
        assert len(findings) == 2
        assert count == 0

    def test_same_file_different_lines_not_deduped(self):
        """Same file but different line numbers are NOT deduplicated."""
        a = make_finding(file="app.py", line_start=10, summary="Issue A", confidence=0.9)
        b = make_finding(file="app.py", line_start=11, summary="Issue B", confidence=0.8)
        findings, count = _deduplicate_with_agreement([a, b])
        assert len(findings) == 2
        assert count == 0

    # ------------------------------------------------------------------
    # agreed_by population
    # ------------------------------------------------------------------

    def test_agreed_by_populated_with_other_agent_types(self):
        """agreed_by lists the agent_types of agents that also flagged the location."""
        sec = make_finding(agent_type="security", line_start=10, summary="Issue", confidence=0.9)
        qual = make_finding(agent_type="quality", line_start=10, summary="Issue", confidence=0.7)
        findings, _ = _deduplicate_with_agreement([sec, qual])
        assert len(findings) == 1
        assert "quality" in findings[0].agreed_by

    def test_agreed_by_excludes_winner_agent_type(self):
        """The winner's own agent_type is not listed in agreed_by."""
        sec = make_finding(agent_type="security", line_start=10, summary="Issue", confidence=0.9)
        qual = make_finding(agent_type="quality", line_start=10, summary="Issue", confidence=0.7)
        findings, _ = _deduplicate_with_agreement([sec, qual])
        assert findings[0].agent_type not in findings[0].agreed_by

    def test_agreed_by_empty_for_unique_location(self):
        """A finding at a unique location has an empty agreed_by list."""
        f = make_finding(line_start=99, summary="Unique")
        findings, _ = _deduplicate_with_agreement([f])
        assert findings[0].agreed_by == []

    def test_agreed_by_with_three_agents(self):
        """Three agents flagging the same location: agreed_by has the two non-winners."""
        sec = make_finding(agent_type="security", line_start=10, summary="I", confidence=0.95)
        qual = make_finding(agent_type="quality", line_start=10, summary="I", confidence=0.75)
        perf = make_finding(agent_type="performance", line_start=10, summary="I", confidence=0.65)
        findings, count = _deduplicate_with_agreement([sec, qual, perf])
        assert len(findings) == 1
        assert count == 1
        assert set(findings[0].agreed_by) == {"quality", "performance"}

    # ------------------------------------------------------------------
    # Confidence boost from agreement
    # ------------------------------------------------------------------

    def test_confidence_boosted_by_0_1_per_agreeing_agent(self):
        """Each agreeing agent adds 0.1 to the winner's confidence."""
        sec = make_finding(agent_type="security", line_start=10, summary="I", confidence=0.8)
        qual = make_finding(agent_type="quality", line_start=10, summary="I", confidence=0.6)
        findings, _ = _deduplicate_with_agreement([sec, qual])
        # 1 agreeing agent → 0.8 + 0.1 = 0.9
        assert abs(findings[0].confidence - 0.9) < 1e-9

    def test_confidence_boost_capped_at_1_0(self):
        """Confidence after boost cannot exceed 1.0."""
        sec = make_finding(agent_type="security", line_start=10, summary="I", confidence=0.95)
        qual = make_finding(agent_type="quality", line_start=10, summary="I", confidence=0.80)
        perf = make_finding(agent_type="performance", line_start=10, summary="I", confidence=0.70)
        findings, _ = _deduplicate_with_agreement([sec, qual, perf])
        # 0.95 + 0.1 + 0.1 = 1.15 → capped at 1.0
        assert findings[0].confidence <= 1.0
        assert findings[0].confidence == 1.0

    def test_confidence_boost_with_two_agreeing_agents(self):
        """Two agreeing agents add 0.2 total to the winner's confidence."""
        sec = make_finding(agent_type="security", line_start=10, summary="I", confidence=0.7)
        qual = make_finding(agent_type="quality", line_start=10, summary="I", confidence=0.5)
        perf = make_finding(agent_type="performance", line_start=10, summary="I", confidence=0.4)
        findings, _ = _deduplicate_with_agreement([sec, qual, perf])
        # 0.7 + 0.1 * 2 = 0.9
        assert abs(findings[0].confidence - 0.9) < 1e-9

    def test_no_confidence_boost_for_unique_location(self):
        """A finding with no agreement gets no confidence boost."""
        f = make_finding(line_start=7, summary="Unique", confidence=0.75)
        findings, _ = _deduplicate_with_agreement([f])
        assert findings[0].confidence == 0.75

    # ------------------------------------------------------------------
    # agreement_count returned by dedup
    # ------------------------------------------------------------------

    def test_agreement_count_zero_for_all_unique_locations(self):
        """agreement_count is 0 when every finding is at a distinct location."""
        fs = [make_finding(line_start=i, summary=f"I{i}") for i in range(1, 5)]
        _, count = _deduplicate_with_agreement(fs)
        assert count == 0

    def test_agreement_count_one_for_single_shared_location(self):
        """agreement_count is 1 when exactly one location is shared."""
        a = make_finding(agent_type="security", line_start=10, summary="S", confidence=0.9)
        b = make_finding(agent_type="quality", line_start=10, summary="S", confidence=0.7)
        c = make_finding(agent_type="security", line_start=20, summary="T", confidence=0.8)
        _, count = _deduplicate_with_agreement([a, b, c])
        assert count == 1

    def test_agreement_count_matches_number_of_shared_locations(self):
        """agreement_count equals the total number of locations flagged by 2+ agents."""
        shared1_a = make_finding(agent_type="security", file="app.py", line_start=5, summary="A", confidence=0.9)
        shared1_b = make_finding(agent_type="quality", file="app.py", line_start=5, summary="B", confidence=0.7)
        shared2_a = make_finding(agent_type="security", file="app.py", line_start=15, summary="C", confidence=0.85)
        shared2_b = make_finding(agent_type="quality", file="app.py", line_start=15, summary="D", confidence=0.65)
        unique = make_finding(agent_type="security", file="utils.py", line_start=1, summary="E", confidence=0.8)
        _, count = _deduplicate_with_agreement([shared1_a, shared1_b, shared2_a, shared2_b, unique])
        assert count == 2


# ---------------------------------------------------------------------------
# TestSeverityOrder — SEVERITY_ORDER constant
# ---------------------------------------------------------------------------

class TestSeverityOrder:
    """Tests for the SEVERITY_ORDER module-level constant."""

    def test_severity_order_values(self):
        """SEVERITY_ORDER maps the three severities to 0, 1, 2."""
        assert SEVERITY_ORDER["critical"] == 0
        assert SEVERITY_ORDER["warning"] == 1
        assert SEVERITY_ORDER["suggestion"] == 2

    def test_critical_has_highest_priority(self):
        """critical sorts before warning, which sorts before suggestion."""
        assert SEVERITY_ORDER["critical"] < SEVERITY_ORDER["warning"]
        assert SEVERITY_ORDER["warning"] < SEVERITY_ORDER["suggestion"]


# ---------------------------------------------------------------------------
# TestAggregateIntegration — end-to-end scenarios
# ---------------------------------------------------------------------------

class TestAggregateIntegration:
    """Integration-style tests that exercise the full aggregate() pipeline."""

    def test_full_pipeline_multiple_specialists_with_overlap(self):
        """Complex scenario: two specialists, overlapping location, sorting, and cap."""
        sec_findings = [
            Finding(
                agent_type="security",
                file="app.py",
                line_start=10,
                severity="critical",
                category="security",
                summary="Hardcoded API key",
                confidence=0.95,
            ),
            Finding(
                agent_type="security",
                file="app.py",
                line_start=30,
                severity="warning",
                category="security",
                summary="Weak cipher",
                confidence=0.7,
            ),
        ]
        qual_findings = [
            Finding(
                agent_type="quality",
                file="app.py",
                line_start=10,
                severity="critical",
                category="bug",
                summary="Null pointer",
                confidence=0.75,
            ),
            Finding(
                agent_type="quality",
                file="utils.py",
                line_start=5,
                severity="suggestion",
                category="style",
                summary="Rename variable",
                confidence=0.5,
            ),
        ]
        result = aggregate(
            [
                SpecialistResult(agent_type="security", status="success", findings=sec_findings),
                SpecialistResult(agent_type="quality", status="success", findings=qual_findings),
            ],
            max_total=3,
        )

        assert len(result.findings) == 3
        # First finding must be critical (app.py:10 wins with security agent, confidence 0.95+0.1=1.0)
        assert result.findings[0].severity == "critical"
        assert result.findings[0].file == "app.py"
        assert result.findings[0].line_start == 10
        assert "quality" in result.findings[0].agreed_by
        assert result.findings[0].confidence == 1.0
        # agreement detected
        assert result.agreement_count == 1
        # specialist_statuses correct
        assert result.specialist_statuses == {"security": "success", "quality": "success"}
        # overall_confidence is the mean over the 3 retained findings
        expected_conf = round(
            sum(f.confidence for f in result.findings) / len(result.findings), 2
        )
        assert result.overall_confidence == expected_conf

    def test_all_error_specialists_returns_empty_findings(self):
        """When every specialist errors, the review has no findings but has status entries."""
        result = aggregate([
            make_specialist(agent_type="security", status="error", error="timeout"),
            make_specialist(agent_type="quality", status="error", error="rate limit"),
        ])
        assert result.findings == []
        assert result.overall_confidence == 0.0
        assert result.specialist_statuses == {"security": "error", "quality": "error"}

    def test_mixed_success_and_error_specialists(self):
        """Findings from successful specialists appear even when others error."""
        result = aggregate([
            make_specialist(
                agent_type="security",
                status="success",
                findings=[make_finding(agent_type="security", line_start=1, summary="SQL inj")],
            ),
            make_specialist(agent_type="quality", status="error", error="timeout"),
        ])
        assert len(result.findings) == 1
        assert result.specialist_statuses["security"] == "success"
        assert result.specialist_statuses["quality"] == "error"

    def test_three_way_agreement_boosts_and_populates(self):
        """Three agents at the same location: agreed_by has two entries, confidence boosted 0.2."""
        line = 42
        results = [
            SpecialistResult(
                agent_type="security",
                status="success",
                findings=[make_finding(agent_type="security", line_start=line, summary="I", confidence=0.7)],
            ),
            SpecialistResult(
                agent_type="quality",
                status="success",
                findings=[make_finding(agent_type="quality", line_start=line, summary="I", confidence=0.5)],
            ),
            SpecialistResult(
                agent_type="performance",
                status="success",
                findings=[make_finding(agent_type="performance", line_start=line, summary="I", confidence=0.4)],
            ),
        ]
        result = aggregate(results)
        assert len(result.findings) == 1
        winner = result.findings[0]
        assert winner.agent_type == "security"
        assert set(winner.agreed_by) == {"quality", "performance"}
        assert abs(winner.confidence - 0.9) < 1e-9
        assert result.agreement_count == 1

    def test_max_total_default_is_15(self):
        """Default max_total is 15 findings."""
        findings = [
            make_finding(line_start=i, summary=f"Issue {i}", severity="warning", confidence=0.8)
            for i in range(1, 25)
        ]
        result = aggregate([make_specialist(findings=findings)])
        assert len(result.findings) == 15

    def test_findings_with_suggestion_and_rationale_preserved(self):
        """Optional fields suggestion and rationale survive through aggregation."""
        f = Finding(
            agent_type="security",
            file="app.py",
            line_start=10,
            severity="critical",
            category="security",
            summary="Hardcoded API key",
            confidence=0.95,
            suggestion="Move to environment variable",
            rationale="Keys in source code are leaked via version control.",
        )
        result = aggregate([make_specialist(findings=[f])])
        assert result.findings[0].suggestion == "Move to environment variable"
        assert result.findings[0].rationale == "Keys in source code are leaked via version control."
