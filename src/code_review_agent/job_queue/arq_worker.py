"""ARQ worker definition — processes review jobs from the queue."""
from __future__ import annotations

import asyncio
import time

import structlog
from arq import cron
from arq.connections import RedisSettings

from ..config import load_config

logger = structlog.get_logger()


async def review_job(ctx: dict, review_id: str, payload: dict) -> dict:
    """Execute a PR review via the workflow engine.

    Called by ARQ when a job is dequeued. The actual orchestrator
    is wired in Milestone 4; this is the job entry point.
    """
    log = logger.bind(review_id=review_id)
    log.info("review_job.start")

    engine = ctx.get("workflow_engine")
    if engine is None:
        log.warning("review_job.no_engine", msg="workflow engine not yet wired")
        return {"review_id": review_id, "status": "skipped"}

    from ..database import review_store
    from ..observability.events import get_events_pool

    persist = get_events_pool() is not None
    started = time.monotonic()
    if persist:
        await review_store.start_review(
            review_id, payload.get("pr_number", 0), payload.get("repo", ""),
            payload.get("commit_sha", ""),
        )

    try:
        result = await engine.run(review_id, payload)
    except Exception:
        log.exception("review_job.failed")
        if persist:
            await review_store.fail_review(review_id, time.monotonic() - started)
        raise

    duration = time.monotonic() - started
    if persist:
        if result.get("status") == "failed":
            await review_store.fail_review(review_id, duration)
        else:
            await asyncio.sleep(0.5)  # let fire-and-forget event inserts land before summing cost
            cost = await review_store.get_review_cost(review_id)
            await review_store.complete_review(review_id, result, duration, cost)
    log.info("review_job.done", status=result.get("status"), duration_s=round(duration, 1))
    return result


async def startup(ctx: dict) -> None:
    """ARQ worker startup hook — initialize shared resources."""
    logger.info("arq_worker.startup")
    cfg = load_config()
    ctx["config"] = cfg

    if cfg.database_url:
        from ..observability.events import init_events_db
        await init_events_db(cfg.database_url)
        logger.info("arq_worker.events_db_ready")

    from ..orchestrator.langgraph_engine import LangGraphEngine
    ctx["workflow_engine"] = LangGraphEngine(cfg)
    logger.info("arq_worker.engine_ready")


async def shutdown(ctx: dict) -> None:
    """ARQ worker shutdown hook — clean up resources."""
    logger.info("arq_worker.shutdown")


class WorkerSettings:
    """ARQ worker settings — run with `arq code_review_agent.job_queue.arq_worker.WorkerSettings`."""

    functions = [review_job]
    on_startup = startup
    on_shutdown = shutdown
    max_jobs = 10
    job_timeout = 600

    redis_settings = RedisSettings.from_dsn(load_config().redis_url)
