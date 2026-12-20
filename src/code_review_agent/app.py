"""FastAPI application factory with lifespan management."""
from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import load_config
from .memory.redis_client import close_redis, init_redis

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = load_config()

    # --- Startup ---
    if cfg.redis_url:
        try:
            await init_redis(cfg.redis_url)
            logger.info("startup.redis", url=cfg.redis_url)
        except Exception:
            logger.warning("startup.redis_failed", url=cfg.redis_url)

        try:
            from arq.connections import create_pool, RedisSettings
            arq_pool = await create_pool(RedisSettings.from_dsn(cfg.redis_url))
            app.state.arq_pool = arq_pool
            logger.info("startup.arq_pool")
        except Exception:
            logger.warning("startup.arq_pool_failed")

    if cfg.database_url:
        try:
            from .database.postgres import init_db
            await init_db(cfg.database_url)
            logger.info("startup.database", url=cfg.database_url[:30] + "...")
        except Exception:
            logger.warning("startup.database_failed")

        try:
            from .observability.events import init_events_db
            await init_events_db(cfg.database_url)
            logger.info("startup.events_db")
        except Exception:
            logger.warning("startup.events_db_failed")

    logger.info("startup.complete")

    yield

    # --- Shutdown ---
    if hasattr(app.state, "arq_pool"):
        await app.state.arq_pool.aclose()
    await close_redis()
    try:
        from .observability.events import close_events_db
        await close_events_db()
    except Exception:
        pass
    try:
        from .database.postgres import close_db
        await close_db()
    except Exception:
        pass
    logger.info("shutdown.complete")


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI PR Review Agent",
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from .webhook_receiver.router import router as webhook_router
    from .api.queue import router as queue_router
    from .api.reviews import router as reviews_router
    from .api.hitl_router import router as hitl_router
    from .api.economics_router import router as economics_router

    app.include_router(webhook_router)
    app.include_router(queue_router)
    app.include_router(reviews_router)
    app.include_router(hitl_router)
    app.include_router(economics_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
