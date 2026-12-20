from __future__ import annotations

import asyncio
import time

import pytest

from code_review_agent.reliability.retry import with_retry
from code_review_agent.reliability.circuit_breaker import CircuitBreaker
from code_review_agent.reliability.timeout import with_timeout


# ---------------------------------------------------------------------------
# with_retry
# ---------------------------------------------------------------------------

class TestWithRetry:
    @pytest.mark.asyncio
    async def test_async_succeeds_on_first_try(self):
        calls = []

        @with_retry(max_retries=3, base_delay=0.0)
        async def fn():
            calls.append(1)
            return "ok"

        result = await fn()
        assert result == "ok"
        assert len(calls) == 1

    @pytest.mark.asyncio
    async def test_async_retries_on_failure_then_succeeds(self):
        calls = []

        @with_retry(max_retries=3, base_delay=0.0)
        async def fn():
            calls.append(1)
            if len(calls) < 3:
                raise ValueError("transient")
            return "ok"

        result = await fn()
        assert result == "ok"
        assert len(calls) == 3

    @pytest.mark.asyncio
    async def test_async_exhausts_retries_and_raises(self):
        @with_retry(max_retries=2, base_delay=0.0)
        async def fn():
            raise RuntimeError("always fails")

        with pytest.raises(RuntimeError, match="always fails"):
            await fn()

    def test_sync_succeeds_on_first_try(self):
        calls = []

        @with_retry(max_retries=3, base_delay=0.0)
        def fn():
            calls.append(1)
            return "ok"

        result = fn()
        assert result == "ok"
        assert len(calls) == 1

    def test_sync_retries_on_failure_then_succeeds(self):
        calls = []

        @with_retry(max_retries=3, base_delay=0.0)
        def fn():
            calls.append(1)
            if len(calls) < 2:
                raise ValueError("transient")
            return "done"

        result = fn()
        assert result == "done"
        assert len(calls) == 2

    def test_sync_exhausts_retries_and_raises(self):
        @with_retry(max_retries=1, base_delay=0.0)
        def fn():
            raise ValueError("boom")

        with pytest.raises(ValueError, match="boom"):
            fn()

    def test_only_retries_specified_exceptions(self):
        calls = []

        @with_retry(max_retries=5, base_delay=0.0, exceptions=(ValueError,))
        def fn():
            calls.append(1)
            raise TypeError("not retried")

        with pytest.raises(TypeError):
            fn()
        assert len(calls) == 1


# ---------------------------------------------------------------------------
# CircuitBreaker
# ---------------------------------------------------------------------------

class TestCircuitBreaker:
    def test_starts_closed(self):
        cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)
        assert cb.state == "closed"

    def test_opens_after_failure_threshold(self):
        cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)
        for _ in range(3):
            with pytest.raises(RuntimeError):
                cb.call(lambda: (_ for _ in ()).throw(RuntimeError("fail")))
        assert cb.state == "open"

    def test_blocks_calls_when_open(self):
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout=60.0)
        with pytest.raises(RuntimeError):
            cb.call(lambda: (_ for _ in ()).throw(RuntimeError("fail")))
        assert cb.state == "open"
        with pytest.raises(RuntimeError, match="Circuit is open"):
            cb.call(lambda: "should not run")

    def test_transitions_to_half_open_after_timeout(self):
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.0)
        with pytest.raises(RuntimeError):
            cb.call(lambda: (_ for _ in ()).throw(RuntimeError("fail")))
        # recovery_timeout=0 means the check fires immediately
        assert cb.state == "half_open"

    def test_closes_on_success_in_half_open(self):
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout=0.0)
        with pytest.raises(RuntimeError):
            cb.call(lambda: (_ for _ in ()).throw(RuntimeError("fail")))
        # Force to half_open
        assert cb.state == "half_open"
        cb.call(lambda: "ok")
        assert cb.state == "closed"

    def test_success_resets_failure_count(self):
        cb = CircuitBreaker(failure_threshold=3, recovery_timeout=60.0)
        with pytest.raises(RuntimeError):
            cb.call(lambda: (_ for _ in ()).throw(RuntimeError("x")))
        cb.call(lambda: "ok")
        assert cb.state == "closed"
        assert cb._failure_count == 0

    def test_returns_function_result(self):
        cb = CircuitBreaker()
        result = cb.call(lambda: 42)
        assert result == 42


# ---------------------------------------------------------------------------
# with_timeout
# ---------------------------------------------------------------------------

class TestWithTimeout:
    @pytest.mark.asyncio
    async def test_async_completes_fast_function(self):
        @with_timeout(seconds=5.0)
        async def fast():
            return "done"

        assert await fast() == "done"

    @pytest.mark.asyncio
    async def test_async_times_out_slow_function(self):
        @with_timeout(seconds=0.05)
        async def slow():
            await asyncio.sleep(10)

        with pytest.raises(asyncio.TimeoutError):
            await slow()

    def test_sync_completes_fast_function(self):
        @with_timeout(seconds=5.0)
        def fast():
            return "done"

        assert fast() == "done"

    def test_sync_times_out_slow_function(self):
        @with_timeout(seconds=0.05)
        def slow():
            time.sleep(10)

        with pytest.raises(TimeoutError):
            slow()
