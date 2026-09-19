"""LangGraph StateGraph wiring with Send API for parallel fan-out."""
from __future__ import annotations

from langgraph.graph import END, StateGraph

from .nodes import (
    aggregate_findings,
    apply_hitl_gate,
    fan_out_specialists,
    fetch_diff,
    post_results,
    run_specialist,
)
from .state import OrchestratorState


def _route_after_hitl(state: OrchestratorState) -> str:
    if state.get("hitl_required"):
        return END
    return "post_results"


def build_review_graph():
    """Build and compile the review orchestrator graph."""
    g = StateGraph(OrchestratorState)

    g.add_node("fetch_diff", fetch_diff)
    g.add_node("run_specialist", run_specialist)
    g.add_node("aggregate_findings", aggregate_findings)
    g.add_node("apply_hitl_gate", apply_hitl_gate)
    g.add_node("post_results", post_results)

    g.set_entry_point("fetch_diff")
    g.add_conditional_edges("fetch_diff", fan_out_specialists)
    g.add_edge("run_specialist", "aggregate_findings")
    g.add_edge("aggregate_findings", "apply_hitl_gate")
    g.add_conditional_edges("apply_hitl_gate", _route_after_hitl, {END: END, "post_results": "post_results"})
    g.add_edge("post_results", END)

    return g.compile()
