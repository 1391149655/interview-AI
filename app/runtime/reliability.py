from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from .errors import ToolFailure


T = TypeVar("T")


def reliable_call(
    operation: Callable[[], T],
    *,
    max_retries: int = 2,
    backoff_seconds: float = 0.0,
) -> T:
    """Retry only classified transient failures with bounded attempts."""
    import time

    attempts = 0
    while True:
        try:
            return operation()
        except ToolFailure as exc:
            attempts += 1
            if exc.error_type != "transient" or attempts > max_retries:
                raise
            if backoff_seconds:
                time.sleep(backoff_seconds * (2 ** (attempts - 1)))
