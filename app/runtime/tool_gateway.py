from __future__ import annotations

import time
from typing import Callable, Generic, TypeVar

from pydantic import BaseModel

from .errors import ToolFailure


T = TypeVar("T")


class ToolResult(BaseModel, Generic[T]):
    status: str
    value: T | None = None
    error_type: str | None = None
    attempts: int = 0
    duration_ms: int = 0


class ToolGateway:
    def call(
        self,
        tool: Callable[..., T],
        *args,
        max_retries: int = 0,
        **kwargs,
    ) -> ToolResult[T]:
        started = time.perf_counter()
        attempts = 0
        while attempts <= max_retries:
            attempts += 1
            try:
                value = tool(*args, **kwargs)
                return ToolResult(
                    status="success",
                    value=value,
                    attempts=attempts,
                    duration_ms=self._duration_ms(started),
                )
            except ToolFailure as exc:
                if exc.error_type != "transient" or attempts > max_retries:
                    return ToolResult(
                        status="failed",
                        error_type=exc.error_type,
                        attempts=attempts,
                        duration_ms=self._duration_ms(started),
                    )
            except Exception:
                return ToolResult(
                    status="failed",
                    error_type="unknown",
                    attempts=attempts,
                    duration_ms=self._duration_ms(started),
                )

        return ToolResult(
            status="failed",
            error_type="transient",
            attempts=attempts,
            duration_ms=self._duration_ms(started),
        )

    @staticmethod
    def _duration_ms(started: float) -> int:
        return int((time.perf_counter() - started) * 1000)
