"""Node functions for the LangGraph orchestrator."""
from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

from langgraph.types import Send

from ..agent.aggregator import aggregate
from ..agent.base_specialist import SPECIALIST_CLASSES, SpecialistResult
from ..config import Config
from ..github_client import GitHubClient
from .state import OrchestratorState, SpecialistInput

logger = logging.getLogger("code_review_agent")


def fetch_diff(state: OrchestratorState) -> dict[str, Any]:
    """Fetch the PR diff from GitHub if not already present."""
    if state.get("diff"):
        return {}

    config_dict = state.get("config_dict", {})
    token = config_dict.get("github_token")
    repo = state.get("repo", config_dict.get("github_repository", ""))

    if not token or not repo:
        return {"error": "Missing GitHub credentials", "status": "failed"}

    gh = GitHubClient(token, repo)
    pr_number = state["pr_number"]
    diff_text = gh.get_pr_diff(pr_number)
    pr_info = gh.get_pr(pr_number)
    commit_sha = pr_info["head"]["sha"]

    from ..diff import valid_lines_map
    valid_lines = {k: sorted(v) for k, v in valid_lines_map(diff_text).items()}

    return {"diff": diff_text, "valid_lines": valid_lines, "commit_sha": commit_sha}


def fan_out_specialists(state: OrchestratorState) -> list[Send]:
    """Create Send() objects for parallel specialist execution."""
    config_dict = state.get("config_dict", {})
    specialists_cfg = config_dict.get("specialists", {})
    enabled = [name for name, on in specialists_cfg.items() if on]

    sends = []
    for name in enabled:
        inp = SpecialistInput(
            specialist_name=name,
            review_id=state.get("review_id", ""),
            diff=state.get("diff", ""),
            valid_lines=state.get("valid_lines", {}),
            rules=state.get("rules", []),
            repo_root=state.get("repo_root", "."),
            config_dict=config_dict,
        )
        sends.append(Send("run_specialist", inp))
    return sends


def run_specialist(input: SpecialistInput) -> dict[str, Any]:
    """Run a single specialist agent. Called via Send() for parallel execution."""
    name = input["specialist_name"]
    logger.info("[orchestrator] running specialist: %s", name)

    try:
        config = _rebuild_config(input["config_dict"])
        cls = SPECIALIST_CLASSES[name]
        agent = cls(config)
        result = agent.run(
            diff=input["diff"],
            rules=input["rules"],
            valid_lines=input["valid_lines"],
            repo_root=Path(input["repo_root"]),
        )
    except Exception as exc:
        logger.error("[orchestrator] specialist %s crashed: %s", name, exc)
        result = SpecialistResult(agent_type=name, status="error", error=str(exc))

    return {"specialist_results": [result]}


def aggregate_findings(state: OrchestratorState) -> dict[str, Any]:
    """Aggregate findings from all specialists."""
    results = state.get("specialist_results", [])
    config_dict = state.get("config_dict", {})
    max_total = config_dict.get("max_findings_per_review", 15)

    review = aggregate(results, max_total=max_total)

    return {
        "findings": review.findings,
        "overall_confidence": review.overall_confidence,
        "agreement_count": review.agreement_count,
        "specialist_statuses": review.specialist_statuses,
    }


def apply_hitl_gate(state: OrchestratorState) -> dict[str, Any]:
    """Decide whether HITL review is needed."""
    config_dict = state.get("config_dict", {})
    threshold = config_dict.get("confidence_threshold", 0.7)
    confidence = state.get("overall_confidence", 0.0)
    findings = state.get("findings", [])

    has_critical = any(f.severity == "critical" for f in findings)
    low_confidence = confidence < threshold and len(findings) > 0

    if has_critical or low_confidence:
        return {"hitl_required": True, "status": "hitl_pending"}
    return {"hitl_required": False, "status": "completed"}


def post_results(state: OrchestratorState) -> dict[str, Any]:
    """Post review results to GitHub."""
    if state.get("hitl_required"):
        return {}

    config_dict = state.get("config_dict", {})
    token = config_dict.get("github_token")
    repo = state.get("repo", config_dict.get("github_repository", ""))

    if not token or not repo:
        return {}

    try:
        from ..output.formatter import build_summary, conclusion_for

        gh = GitHubClient(token, repo)
        findings = state.get("findings", [])
        pr_number = state.get("pr_number")
        commit_sha = state.get("commit_sha")

        if pr_number and commit_sha:
            review_obj = type("R", (), {
                "findings": findings,
                "specialist_statuses": state.get("specialist_statuses", {}),
                "overall_confidence": state.get("overall_confidence", 0.0),
                "agreement_count": state.get("agreement_count", 0),
            })()

            summary = build_summary(review_obj)
            conclusion = conclusion_for(findings, blocking=config_dict.get("severity_blocking", "critical"))
            gh.post_review(pr_number, commit_sha, findings, summary)
            try:
                gh.set_check(commit_sha, conclusion=conclusion, title=f"AI review: {len(findings)} finding(s)", summary=summary)
            except Exception as exc:  # check runs need a GitHub App; a PAT gets 403
                logger.warning("[orchestrator] check run skipped: %s", exc)
    except Exception as exc:
        logger.error("[orchestrator] failed to post results: %s", exc)

    return {"status": "completed"}


def _rebuild_config(config_dict: dict[str, Any]) -> Config:
    """Reconstruct a Config object from a serialized dict."""
    cfg = Config()
    for key, value in config_dict.items():
        if hasattr(cfg, key):
            setattr(cfg, key, value)
    return cfg
