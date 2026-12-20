"""Shared exception hierarchy for the review agent."""
from __future__ import annotations


class ReviewAgentError(Exception):
    """Base exception for all review agent errors."""


class BudgetExceeded(ReviewAgentError):
    """Raised when a review would exceed the daily budget cap."""

    def __init__(self, spent: float, limit: float) -> None:
        self.spent = spent
        self.limit = limit
        super().__init__(f"Daily budget exceeded: ${spent:.2f} / ${limit:.2f}")


class WebhookValidationError(ReviewAgentError):
    """Raised when webhook signature verification fails."""


class IdempotencyDuplicate(ReviewAgentError):
    """Raised when a duplicate webhook delivery is detected."""

    def __init__(self, delivery_id: str) -> None:
        self.delivery_id = delivery_id
        super().__init__(f"Duplicate delivery: {delivery_id}")
