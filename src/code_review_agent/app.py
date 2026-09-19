"""FastAPI application factory with lifespan management."""
from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from .config import load_config
from .memory.redis_client import close_redis, init_redis

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = load_config()

    if cfg.redis_url:
        try:
            await init_redis(cfg.redis_url)
            logger.info("startup.redis", url=cfg.redis_url)
        except Exception:
            logger.warning("startup.redis_failed", url=cfg.redis_url)

    logger.info("startup.complete")
    yield

    await close_redis()
    logger.info("shutdown.complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI PR Review Agent",
        version="0.1.0",
        lifespan=lifespan,
    )

    from .webhook_receiver.router import router as webhook_router

    app.include_router(webhook_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
