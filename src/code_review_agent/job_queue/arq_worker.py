"""ARQ worker definition — processes review jobs from the queue."""
from __future__ import annotations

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

    try:
        engine = ctx.get("workflow_engine")
        if engine is None:
            log.warning("review_job.no_engine", msg="workflow engine not yet wired")
            return {"review_id": review_id, "status": "skipped"}

        result = await engine.run(review_id, payload)
        log.info("review_job.done", status=result.get("status"))
        return result
    except Exception:
        log.exception("review_job.failed")
        raise


async def startup(ctx: dict) -> None:
    """ARQ worker startup hook — initialize shared resources."""
    logger.info("arq_worker.startup")
    cfg = load_config()
    ctx["config"] = cfg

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

    @staticmethod
    def redis_settings() -> RedisSettings:
        cfg = load_config()
        return RedisSettings.from_dsn(cfg.redis_url)
