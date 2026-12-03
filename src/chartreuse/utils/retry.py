import functools
import logging
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


def retry_with_backoff[**P, R](
    exceptions: tuple[type[BaseException], ...],
    *,
    is_final: Callable[[BaseException], bool] | None = None,
    max_wait: float = 360.0,
    initial_delay: float = 2.0,
    max_delay: float = 30.0,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """
    Retry the decorated function on the given exceptions. The delay doubles from initial_delay up to
    max_delay. No retry starts later than max_wait seconds after the first attempt: the default budget
    survives a database outage of 5 minutes. The last error goes to the caller.

    is_final marks the errors that a retry cannot fix, such as a missing driver: they go to the caller
    at once.

    Use it only on calls that a retry cannot make worse, such as read-only database checks.
    """

    def decorator(function: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            start = time.monotonic()
            delay = initial_delay
            while True:
                try:
                    return function(*args, **kwargs)
                except exceptions as e:
                    if is_final is not None and is_final(e):
                        raise
                    if time.monotonic() - start + delay > max_wait:
                        raise
                    logger.warning("%s failed: %s. Retrying in %.0f seconds...", function.__name__, e, delay)
                    time.sleep(delay)
                    delay = min(delay * 2, max_delay)

        return wrapper

    return decorator
