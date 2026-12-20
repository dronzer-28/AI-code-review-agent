"""OpenTelemetry span integration (optional wrapper around events)."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Generator

from .events import emit_agent_event
from .workflow_context import get_review_id, new_span_id

import time


@contextmanager
def trace_span(
    name: str,
    agent_type: str | None = None,
    **extra: Any,
) -> Generator[dict[str, Any], None, None]:
    """Context manager that emits span.start and span.end events."""
    span_id = new_span_id()
    span_data: dict[str, Any] = {"span_id": span_id, **extra}
    start = time.monotonic()

    import asyncio
    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(
            emit_agent_event(
                f"{name}.start",
                agent_type=agent_type,
                payload=span_data,
            )
        )
        yield span_data
    finally:
        duration_ms = int((time.monotonic() - start) * 1000)
        span_data["duration_ms"] = duration_ms
        loop.run_until_complete(
            emit_agent_event(
                f"{name}.end",
                agent_type=agent_type,
                payload=span_data,
                duration_ms=duration_ms,
            )
        )
        loop.close()
