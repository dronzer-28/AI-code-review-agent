"""Tool implementations exposed to the LLM."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..llm.base import ToolSpec
from ..output.schema import Finding


def build_tool_specs(agent_type: str) -> list[ToolSpec]:
    return [
        ToolSpec(
            name="read_file",
            description="Read a file from the repository checkout. Optionally limit to a line range.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Repo-relative path."},
                    "start": {"type": "integer", "description": "1-indexed start line (optional)."},
                    "end": {"type": "integer", "description": "1-indexed end line (optional)."},
                },
                "required": ["path"],
            },
        ),
        ToolSpec(
            name="search_code",
            description="Search the repository with ripgrep/grep. Returns matching file:line snippets.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Regex or literal string to search."},
                },
                "required": ["query"],
            },
        ),
        ToolSpec(
            name="record_finding",
            description="Record a single code review finding on a specific line of a file in the diff.",
            parameters={
                "type": "object",
                "properties": {
                    "file": {"type": "string", "description": "File path relative to repo root."},
                    "line_start": {"type": "integer", "description": "Start line number in the new file."},
                    "line_end": {
                        "type": "integer",
                        "description": "End line number (optional, for multi-line findings).",
                    },
                    "severity": {"type": "string", "enum": ["critical", "warning", "suggestion"]},
                    "category": {
                        "type": "string",
                        "enum": ["bug", "security", "style", "performance", "other"],
                    },
                    "summary": {"type": "string", "description": "Clear explanation of the issue."},
                    "suggestion": {"type": "string", "description": "How to fix the issue (optional)."},
                    "confidence": {
                        "type": "number",
                        "description": "How confident you are (0.0 to 1.0, default 0.8).",
                    },
                    "rationale": {
                        "type": "string",
                        "description": "Why you believe this is an issue (optional).",
                    },
                },
                "required": ["file", "line_start", "severity", "category", "summary"],
            },
        ),
    ]


TOOL_SPECS = build_tool_specs("general")


def run_tool(
    name: str,
    args: dict[str, Any],
    *,
    repo_root: Path,
    valid_lines: dict[str, list[int]],
    findings: list[Finding],
    max_findings: int,
    agent_type: str = "quality",
) -> str:
    if name == "read_file":
        return _read_file(repo_root, args)
    if name == "search_code":
        return _search_code(repo_root, args)
    if name == "record_finding":
        return _record_finding(args, valid_lines, findings, max_findings, agent_type)
    return f"ERROR: unknown tool '{name}'"


def _read_file(repo_root: Path, args: dict[str, Any]) -> str:
    rel = args.get("path", "")
    start = args.get("start")
    end = args.get("end")
    path = (repo_root / rel).resolve()
    if not str(path).startswith(str(repo_root.resolve())):
        return "ERROR: path escapes repo root"
    if not path.exists() or not path.is_file():
        return f"ERROR: file not found: {rel}"
    try:
        lines = path.read_text(errors="replace").splitlines()
    except Exception as e:  # noqa: BLE001
        return f"ERROR: {e}"
    if start or end:
        s = max(1, int(start or 1))
        e = min(len(lines), int(end or len(lines)))
        selected = lines[s - 1 : e]
        numbered = [f"{s + i}: {ln}" for i, ln in enumerate(selected)]
        return "\n".join(numbered)
    if len(lines) > 400:
        numbered = [f"{i + 1}: {ln}" for i, ln in enumerate(lines[:400])]
        return "\n".join(numbered) + f"\n... ({len(lines) - 400} more lines truncated)"
    return "\n".join(f"{i + 1}: {ln}" for i, ln in enumerate(lines))


def _search_code(repo_root: Path, args: dict[str, Any]) -> str:
    query = args.get("query", "")
    if not query:
        return "ERROR: empty query"
    try:
        result = subprocess.run(
            ["grep", "-rn", "--binary-files=without-match", query, "."],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except Exception as e:  # noqa: BLE001
        return f"ERROR: {e}"
    out = result.stdout.strip()
    if not out:
        return "(no matches)"
    lines = out.splitlines()[:40]
    return "\n".join(lines)


def _record_finding(
    args: dict[str, Any],
    valid_lines: dict[str, list[int]],
    findings: list[Finding],
    max_findings: int,
    agent_type: str,
) -> str:
    if len(findings) >= max_findings:
        return f"ERROR: finding cap reached ({max_findings}); skipping."
    args_with_agent = {**args, "agent_type": agent_type}
    try:
        f = Finding(**args_with_agent)
    except ValidationError as e:
        return f"ERROR: invalid finding: {e}"
    allowed = set(valid_lines.get(f.file, []))
    if allowed and f.line_start not in allowed:
        return (
            f"ERROR: line {f.line_start} is not in the diff for {f.file}. "
            f"Valid added lines: {sorted(allowed)[:20]}"
        )
    key = f.dedupe_key()
    if any(existing.dedupe_key() == key for existing in findings):
        return "OK (duplicate suppressed)"
    findings.append(f)
    return f"OK: recorded finding {len(findings)}"
