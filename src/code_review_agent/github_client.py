"""Thin GitHub REST client for diffs, reviews, and check runs."""
from __future__ import annotations

from typing import Any

import httpx

from .output.schema import Finding

API = "https://api.github.com"


class GitHubClient:
    def __init__(self, token: str, repo: str) -> None:
        self.repo = repo  # "owner/repo"
        self._http = httpx.Client(
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "code-review-agent",
            },
            timeout=30.0,
        )

    def get_pr(self, number: int) -> dict[str, Any]:
        r = self._http.get(f"{API}/repos/{self.repo}/pulls/{number}")
        r.raise_for_status()
        return r.json()

    def get_pr_diff(self, number: int) -> str:
        r = self._http.get(
            f"{API}/repos/{self.repo}/pulls/{number}",
            headers={"Accept": "application/vnd.github.v3.diff"},
        )
        r.raise_for_status()
        return r.text

    def post_review(
        self,
        number: int,
        commit_sha: str,
        findings: list[Finding],
        summary: str,
    ) -> dict[str, Any]:
        comments = [
            {
                "path": f.file,
                "line": f.line_start,
                "side": "RIGHT",
                "body": _format_comment(f),
            }
            for f in findings
        ]
        payload = {
            "commit_id": commit_sha,
            "body": summary,
            "event": "COMMENT",
            "comments": comments,
        }
        r = self._http.post(
            f"{API}/repos/{self.repo}/pulls/{number}/reviews", json=payload
        )
        r.raise_for_status()
        return r.json()

    def set_check(
        self,
        sha: str,
        conclusion: str,  # "success" | "failure" | "neutral"
        title: str,
        summary: str,
    ) -> dict[str, Any]:
        payload = {
            "name": "ai-code-review",
            "head_sha": sha,
            "status": "completed",
            "conclusion": conclusion,
            "output": {"title": title, "summary": summary},
        }
        r = self._http.post(f"{API}/repos/{self.repo}/check-runs", json=payload)
        r.raise_for_status()
        return r.json()


def _format_comment(f: Finding) -> str:
    body = f"**{f.severity.upper()} / {f.category}** [{f.agent_type}] — {f.summary}"
    if f.agreed_by:
        body += f"\n\n_Also flagged by: {', '.join(f.agreed_by)}_"
    if f.suggestion:
        body += f"\n\n**Suggestion:** {f.suggestion}"
    if f.confidence < 1.0:
        body += f"\n\n_Confidence: {f.confidence:.0%}_"
    return body
