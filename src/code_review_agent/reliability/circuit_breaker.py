from __future__ import annotations

import time
from typing import Any, Callable

_CLOSED = "closed"
_OPEN = "open"
_HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
    ) -> None:
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout
        self._failure_count = 0
        self._state = _CLOSED
        self._opened_at: float | None = None

    @property
    def state(self) -> str:
        if self._state == _OPEN:
            # Transition to half_open once the recovery window has elapsed.
            if time.monotonic() - self._opened_at >= self._recovery_timeout:  # type: ignore[operator]
                self._state = _HALF_OPEN
        return self._state

    def call(self, func: Callable, *args: Any, **kwargs: Any) -> Any:
        current = self.state
        if current == _OPEN:
            raise RuntimeError("Circuit is open; calls are blocked.")

        try:
            result = func(*args, **kwargs)
        except Exception:
            self._record_failure()
            raise

        self._record_success()
        return result

    def _record_failure(self) -> None:
        self._failure_count += 1
        if self._state == _HALF_OPEN or self._failure_count >= self._failure_threshold:
            self._state = _OPEN
            self._opened_at = time.monotonic()

    def _record_success(self) -> None:
        if self._state == _HALF_OPEN:
            self._state = _CLOSED
        self._failure_count = 0
