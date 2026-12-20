"""ContextVar-based propagation for review_id and span_id."""
from __future__ import annotations

import uuid
from contextvars import ContextVar

_review_id: ContextVar[str] = ContextVar("review_id", default="")
_span_id: ContextVar[str] = ContextVar("span_id", default="")


def set_review_id(review_id: str) -> None:
    _review_id.set(review_id)


def get_review_id() -> str:
    return _review_id.get()


def new_span_id() -> str:
    sid = str(uuid.uuid4())[:8]
    _span_id.set(sid)
    return sid


def get_span_id() -> str:
    return _span_id.get()
