"""CLI entry point: `review` command."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import typer

from .agent.graph import build_graph
from .agent.state import AgentState
from .config import load_config
from .diff import valid_lines_map
from .github_client import GitHubClient
from .llm.ollama import OllamaProvider
from .output.formatter import build_summary, conclusion_for

app = typer.Typer(add_completion=False, help="AI-powered PR code review agent.")


@app.command()
def review(
    pr: int | None = typer.Option(None, help="GitHub PR number (requires GITHUB_TOKEN + GITHUB_REPOSITORY)."),
    diff: Path | None = typer.Option(None, help="Path to a local unified diff file (for dry-run)."),
    repo_root: Path = typer.Option(Path("."), help="Repo checkout root."),
    rules_path: Path = typer.Option(Path("config/rules.yaml"), help="Path to rules.yaml."),
    dry_run: bool = typer.Option(False, help="Print findings as JSON; do not post to GitHub."),
) -> None:
    cfg = load_config(rules_path)

    if pr is None and diff is None:
        typer.echo("ERROR: provide --pr or --diff", err=True)
        raise typer.Exit(2)

    gh: GitHubClient | None = None
    diff_text: str
    commit_sha: str | None = None

    if pr is not None:
        if not (cfg.github_token and cfg.github_repository):
            typer.echo("ERROR: GITHUB_TOKEN and GITHUB_REPOSITORY must be set for --pr", err=True)
            raise typer.Exit(2)
        gh = GitHubClient(cfg.github_token, cfg.github_repository)
        pr_info = gh.get_pr(pr)
        commit_sha = pr_info["head"]["sha"]
        diff_text = gh.get_pr_diff(pr)
    else:
        diff_text = diff.read_text()  # type: ignore[union-attr]

    if cfg.llm_provider == "anthropic":
        from .llm.anthropic import AnthropicProvider                                       
        if not cfg.anthropic_api_key:                                                      
            typer.echo("ERROR: ANTHROPIC_API_KEY must be set for llm_provider=anthropic",  
err=True)                                                                                  
            raise typer.Exit(2)
        llm = AnthropicProvider(api_key=cfg.anthropic_api_key, model=cfg.anthropic_model)  
    else:                                                                                  
        llm = OllamaProvider(model=cfg.ollama_model, host=cfg.ollama_host)
    graph = build_graph(llm, repo_root=repo_root)

    initial: AgentState = {
        "pr_number": pr or 0,
        "repo_root": str(repo_root),
        "diff": diff_text,
        "files": {},
        "valid_lines": {k: sorted(v) for k, v in valid_lines_map(diff_text).items()},
        "rules": cfg.rules,
        "messages": [],
        "findings": [],
        "iterations": 0,
        "max_iterations": cfg.max_iterations,
        "max_findings": cfg.max_findings_per_review,
    }
    final_state = graph.invoke(initial)
    findings = final_state["findings"]
    summary = build_summary(findings)
    conclusion = conclusion_for(findings, blocking=cfg.severity_blocking)

    if dry_run or gh is None:
        out = {
            "summary": summary,
            "conclusion": conclusion,
            "findings": [f.model_dump() for f in findings],
        }
        json.dump(out, sys.stdout, indent=2)
        sys.stdout.write("\n")
        return

    assert commit_sha is not None
    assert pr is not None
    gh.post_review(pr, commit_sha, findings, summary)
    gh.set_check(
        commit_sha,
        conclusion=conclusion,
        title=f"AI review: {len(findings)} finding(s)",
        summary=summary,
    )
    if conclusion == "failure":
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
