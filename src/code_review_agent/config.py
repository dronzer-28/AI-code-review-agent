"""Load rules.yaml and environment configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml


@dataclass
class Config:
    rules: list[str] = field(default_factory=list)
    max_findings_per_review: int = 20
    severity_blocking: str = "critical"
    ollama_host: str = "http://localhost:11434"
    llm_provider: str = "ollama"          # "ollama" | "anthropic"
    ollama_model: str = "qwen2.5-coder:7b"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-6"
    github_token: str | None = None
    github_repository: str | None = None  # "owner/repo"
    max_iterations: int = 15


def load_config(rules_path: Path | str = "config/rules.yaml") -> Config:
    cfg = Config()
    p = Path(rules_path)
    if p.exists():
        data = yaml.safe_load(p.read_text()) or {}
        cfg.rules = list(data.get("rules", []))
        cfg.max_findings_per_review = int(data.get("max_findings_per_review", 20))
        cfg.severity_blocking = str(data.get("severity_blocking", "critical"))

    cfg.llm_provider = os.environ.get("LLM_PROVIDER", cfg.llm_provider)
    cfg.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY")
    cfg.anthropic_model = os.environ.get("ANTHROPIC_MODEL", cfg.anthropic_model)
    cfg.ollama_host = os.environ.get("OLLAMA_HOST", cfg.ollama_host)
    cfg.ollama_model = os.environ.get("OLLAMA_MODEL", cfg.ollama_model)
    cfg.github_token = os.environ.get("GITHUB_TOKEN")
    cfg.github_repository = os.environ.get("GITHUB_REPOSITORY")
    return cfg
