"""LangGraph state machine for the review agent."""
from __future__ import annotations

from pathlib import Path

from langgraph.graph import END, StateGraph

from ..llm.base import LLMProvider, Message
from ..output.schema import Finding
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .state import AgentState
from .tools import TOOL_SPECS, run_tool


def build_graph(llm: LLMProvider, repo_root: Path):
    def build_context(state: AgentState) -> AgentState:
        user = build_user_prompt(
            diff=state["diff"],
            rules=state.get("rules", []),
            max_findings=state.get("max_findings", 20),
        )
        state["messages"] = [
            Message(role="system", content=SYSTEM_PROMPT),
            Message(role="user", content=user),
        ]
        state.setdefault("findings", [])
        state.setdefault("iterations", 0)
        return state

    def llm_node(state: AgentState) -> AgentState:
        state["iterations"] = state.get("iterations", 0) + 1
        resp = llm.chat(state["messages"], TOOL_SPECS)
        state["messages"].append(
            Message(role="assistant", content=resp.content, tool_calls=resp.tool_calls)
        )
        return state

    def tool_node(state: AgentState) -> AgentState:
        last = state["messages"][-1]
        findings: list[Finding] = state["findings"]
        valid_lines = state.get("valid_lines", {})
        for tc in last.tool_calls:
            result = run_tool(
                tc.name,
                tc.arguments,
                repo_root=repo_root,
                valid_lines=valid_lines,
                findings=findings,
                max_findings=state.get("max_findings", 20),
            )
            state["messages"].append(
                Message(role="tool", content=result, tool_call_id=tc.id, name=tc.name)
            )
        return state

    def should_continue(state: AgentState) -> str:
        last = state["messages"][-1]
        if state.get("iterations", 0) >= state.get("max_iterations", 15):
            return "end"
        if last.role == "assistant" and last.tool_calls:
            return "tools"
        return "end"

    g = StateGraph(AgentState)
    g.add_node("build_context", build_context)
    g.add_node("llm", llm_node)
    g.add_node("tools", tool_node)
    g.set_entry_point("build_context")
    g.add_edge("build_context", "llm")
    g.add_conditional_edges("llm", should_continue, {"tools": "tools", "end": END})
    g.add_edge("tools", "llm")
    return g.compile()
