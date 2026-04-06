"""Agent graph test using a stub LLM that emits canned tool calls."""
from __future__ import annotations

from pathlib import Path

from code_review_agent.agent.graph import build_graph
from code_review_agent.agent.state import AgentState
from code_review_agent.diff import valid_lines_map
from code_review_agent.llm.base import LLMResponse, Message, ToolCall, ToolSpec

FIXTURE = Path(__file__).parent / "fixtures" / "sample.diff"


class StubLLM:
    def __init__(self) -> None:
        self.calls = 0

    def chat(self, messages: list[Message], tools: list[ToolSpec]) -> LLMResponse:
        self.calls += 1
        if self.calls == 1:
            return LLMResponse(
                content="",
                tool_calls=[
                    ToolCall(
                        id="t1",
                        name="record_finding",
                        arguments={
                            "file": "app.py",
                            "line": 2,
                            "severity": "critical",
                            "category": "security",
                            "message": "Hardcoded API key.",
                            "suggestion": "Load from environment variable.",
                        },
                    ),
                    ToolCall(
                        id="t2",
                        name="record_finding",
                        arguments={
                            "file": "app.py",
                            "line": 5,
                            "severity": "critical",
                            "category": "security",
                            "message": "SQL injection via string concatenation.",
                        },
                    ),
                ],
            )
        return LLMResponse(content="Done.", tool_calls=[])


def test_agent_records_findings(tmp_path: Path):
    diff_text = FIXTURE.read_text()
    graph = build_graph(StubLLM(), repo_root=tmp_path)
    state: AgentState = {
        "pr_number": 0,
        "repo_root": str(tmp_path),
        "diff": diff_text,
        "files": {},
        "valid_lines": {k: sorted(v) for k, v in valid_lines_map(diff_text).items()},
        "rules": ["No hardcoded secrets."],
        "messages": [],
        "findings": [],
        "iterations": 0,
        "max_iterations": 5,
        "max_findings": 20,
    }
    final = graph.invoke(state)
    findings = final["findings"]
    assert len(findings) == 2
    assert findings[0].file == "app.py"
    assert findings[0].severity == "critical"
    assert findings[1].line == 5
