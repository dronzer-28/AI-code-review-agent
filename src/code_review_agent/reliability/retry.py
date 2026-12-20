from __future__ import annotations

import asyncio
import functools
import random
import time
from typing import Any, Callable


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    exceptions: tuple = (Exception,),
) -> Callable:
    def decorator(func: Callable) -> Callable:
        if asyncio.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                last_exc: BaseException | None = None
                for attempt in range(max_retries + 1):
                    try:
                        return await func(*args, **kwargs)
                    except exceptions as exc:
                        last_exc = exc
                        if attempt == max_retries:
                            break
                        jitter = random.random() * base_delay * (2 ** attempt)
                        await asyncio.sleep(jitter)
                raise last_exc  # type: ignore[misc]

            return async_wrapper
        else:
            @functools.wraps(func)
            def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
                last_exc: BaseException | None = None
                for attempt in range(max_retries + 1):
                    try:
                        return func(*args, **kwargs)
                    except exceptions as exc:
                        last_exc = exc
                        if attempt == max_retries:
                            break
                        jitter = random.random() * base_delay * (2 ** attempt)
                        time.sleep(jitter)
                raise last_exc  # type: ignore[misc]

            return sync_wrapper

    return decorator
