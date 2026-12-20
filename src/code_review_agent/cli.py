"""CLI entry point: `review serve` starts the FastAPI webhook server."""
from __future__ import annotations

from pathlib import Path

import typer

from .config import load_config

app = typer.Typer(add_completion=False, help="AI-powered PR code review agent.")


@app.command()
def serve(
    host: str = typer.Option(None, help="Bind host (overrides SERVER_HOST env)."),
    port: int = typer.Option(None, help="Bind port (overrides SERVER_PORT env)."),
    rules_path: Path = typer.Option(Path("config/rules.yaml"), help="Path to rules.yaml."),
    reload: bool = typer.Option(False, help="Enable auto-reload for development."),
) -> None:
    """Start the webhook server."""
    import uvicorn

    cfg = load_config(rules_path)
    bind_host = host or cfg.server_host
    bind_port = port or cfg.server_port

    uvicorn.run(
        "code_review_agent.app:create_app",
        factory=True,
        host=bind_host,
        port=bind_port,
        reload=reload,
    )


if __name__ == "__main__":
    app()
