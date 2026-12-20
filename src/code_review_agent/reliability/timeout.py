from __future__ import annotations

import asyncio
import concurrent.futures
import functools
from typing import Any, Callable


def with_timeout(seconds: float) -> Callable:
    def decorator(func: Callable) -> Callable:
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                return await asyncio.wait_for(func(*args, **kwargs), timeout=seconds)

            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(func, *args, **kwargs)
                    try:
                        return future.result(timeout=seconds)
                    except concurrent.futures.TimeoutError:
                        raise TimeoutError(
                            f"{func.__qualname__} exceeded {seconds}s timeout"
                        )

            return sync_wrapper

    return decorator
