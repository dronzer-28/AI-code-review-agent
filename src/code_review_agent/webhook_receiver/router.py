"""FastAPI router for GitHub webhook ingestion."""
from __future__ import annotations

import structlog
from fastapi import APIRouter, Header, Request, Response

from ..config import load_config
from ..core.exceptions import IdempotencyDuplicate, WebhookValidationError
from ..memory.redis_client import get_redis
from ..reliability.idempotency import check_and_set
from .parser import parse_pr_webhook
from .validator import verify_signature

logger = structlog.get_logger()
router = APIRouter(prefix="/webhook", tags=["webhook"])


@router.post("/github")
async def github_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(None),
    x_github_delivery: str | None = Header(None),
    x_github_event: str | None = Header(None),
) -> Response:
    cfg = load_config()
    body = await request.body()

    if cfg.github_webhook_secret:
        try:
            verify_signature(body, x_hub_signature_256, cfg.github_webhook_secret)
        except WebhookValidationError as e:
            logger.warning("webhook.invalid_signature", error=str(e))
            return Response(status_code=401, content=str(e))

    if x_github_event != "pull_request":
        return Response(status_code=200, content="ignored")

    payload = await request.json()
    delivery_id = x_github_delivery or ""

    try:
        redis = get_redis()
        await check_and_set(redis, delivery_id)
    except IdempotencyDuplicate:
        logger.info("webhook.duplicate", delivery_id=delivery_id)
        return Response(status_code=200, content="duplicate")
    except RuntimeError:
        pass

    event = parse_pr_webhook(delivery_id, payload)
    if event is None:
        return Response(status_code=200, content="action_ignored")

    log = logger.bind(
        delivery_id=delivery_id,
        pr_number=event.pr_number,
        repo=event.repo,
    )
    log.info("webhook.accepted", action=event.action)

    # Enqueue review job (ARQ enqueue wired in M4 after orchestrator exists)
    arq_pool = getattr(request.app.state, "arq_pool", None)
    if arq_pool is not None:
        await arq_pool.enqueue_job(
            "review_job",
            event.delivery_id,
            event.model_dump(),
        )
        log.info("webhook.enqueued")

    return Response(status_code=202, content="accepted")
