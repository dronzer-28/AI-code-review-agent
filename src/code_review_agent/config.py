"""Load rules.yaml and environment configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

DEFAULT_SPECIALISTS = {
    "security": True,
    "quality": True,
    "tests": True,
    "docs": False,
    "performance": True,
}

SPECIALIST_MODELS: dict[str, str] = {}


@dataclass
class Config:
    # --- Review settings ---
    rules: list[str] = field(default_factory=list)
    max_findings_per_review: int = 15
    max_findings_per_specialist: int = 5
    severity_blocking: str = "critical"
    confidence_threshold: float = 0.7
    max_iterations: int = 10
    specialists: dict[str, bool] = field(default_factory=lambda: dict(DEFAULT_SPECIALISTS))
    specialist_models: dict[str, str] = field(default_factory=lambda: dict(SPECIALIST_MODELS))
    specialist_max_iterations: int = 6

    # --- LLM provider ---
    llm_provider: str = "anthropic"
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-sonnet-4-6"
    openai_api_key: str | None = None
    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-120b"
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:7b"

    # --- GitHub ---
    github_token: str | None = None
    github_repository: str | None = None
    github_webhook_secret: str | None = None

    # --- Server ---
    server_host: str = "0.0.0.0"
    server_port: int = 8000

    # --- Database (Tiger Cloud / Postgres) ---
    database_url: str | None = None

    # --- Redis ---
    redis_url: str = "redis://localhost:6379"

    # --- Economics ---
    daily_budget_usd: float = 50.0

    @property
    def enabled_specialists(self) -> list[str]:
        return [name for name, enabled in self.specialists.items() if enabled]


def load_config(rules_path: Path | str = "config/rules.yaml") -> Config:
    from dotenv import load_dotenv
    load_dotenv()

    cfg = Config()
    p = Path(rules_path)
    if p.exists():
        data = yaml.safe_load(p.read_text()) or {}
        cfg.rules = list(data.get("rules", []))
        cfg.max_findings_per_review = int(data.get("max_findings_per_review", 15))
        cfg.max_findings_per_specialist = int(data.get("max_findings_per_specialist", 5))
        cfg.severity_blocking = str(data.get("severity_blocking", "critical"))
        if "specialists" in data:
            for name, enabled in data["specialists"].items():
                cfg.specialists[name] = bool(enabled)
        if "specialist_models" in data:
            for name, model in data["specialist_models"].items():
                cfg.specialist_models[name] = str(model)
        cfg.specialist_max_iterations = int(data.get("specialist_max_iterations", 6))

    cfg.llm_provider = os.environ.get("LLM_PROVIDER", cfg.llm_provider)
    cfg.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY")
    cfg.anthropic_model = os.environ.get("ANTHROPIC_MODEL", cfg.anthropic_model)
    cfg.openai_api_key = os.environ.get("OPENAI_API_KEY")
    cfg.groq_api_key = os.environ.get("GROQ_API_KEY")
    cfg.groq_model = os.environ.get("GROQ_MODEL", cfg.groq_model)
    cfg.ollama_host = os.environ.get("OLLAMA_HOST", cfg.ollama_host)
    cfg.ollama_model = os.environ.get("OLLAMA_MODEL", cfg.ollama_model)
    cfg.github_token = os.environ.get("GITHUB_TOKEN")
    cfg.github_repository = os.environ.get("GITHUB_REPOSITORY")
    cfg.github_webhook_secret = os.environ.get("GITHUB_WEBHOOK_SECRET")
    cfg.server_host = os.environ.get("SERVER_HOST", cfg.server_host)
    cfg.server_port = int(os.environ.get("SERVER_PORT", cfg.server_port))
    cfg.database_url = os.environ.get("DATABASE_URL")
    cfg.redis_url = os.environ.get("REDIS_URL", cfg.redis_url)
    cfg.daily_budget_usd = float(os.environ.get("DAILY_BUDGET_USD", cfg.daily_budget_usd))
    cfg.confidence_threshold = float(
        os.environ.get("CONFIDENCE_THRESHOLD", cfg.confidence_threshold)
    )
    return cfg
