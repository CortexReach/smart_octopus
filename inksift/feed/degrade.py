"""Graceful-degradation helpers: never let one data source crash a screen."""
from __future__ import annotations

import logging
from typing import Callable, List, Optional, TypeVar

logger = logging.getLogger("inksift.feed")

T = TypeVar("T")


class SourceErrors:
    """Accumulates non-fatal data-source errors surfaced in the screen result."""

    def __init__(self) -> None:
        self._errors: List[str] = []

    def record(self, what: str, exc: BaseException) -> None:
        msg = f"{what}: {type(exc).__name__}: {str(exc)[:160]}"
        self._errors.append(msg)
        logger.warning("inksift data source degraded — %s", msg)

    def note(self, message: str) -> None:
        self._errors.append(message)

    def extend(self, messages: List[str]) -> None:
        self._errors.extend(m for m in messages if m)

    def as_list(self) -> List[str]:
        return list(self._errors)

    def __bool__(self) -> bool:
        return bool(self._errors)


def safe_call(fn: Callable[[], T], *, what: str, errors: Optional[SourceErrors] = None,
              default: Optional[T] = None, retries: int = 1, backoff: float = 1.5) -> Optional[T]:
    """Call ``fn`` with retries; record failures and return ``default`` instead of raising."""
    import time

    last: Optional[BaseException] = None
    for i in range(max(1, retries)):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001 - degradation is intentional
            last = exc
            if i + 1 < retries:
                time.sleep(backoff * (i + 1))
    if errors is not None and last is not None:
        errors.record(what, last)
    return default


__all__ = ["SourceErrors", "safe_call"]
