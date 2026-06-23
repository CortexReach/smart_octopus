"""Typed errors for InkSift.

The host adapter (smart_octopus) maps exceptions to HTTP responses:
- ``ValueError`` -> 400 (inksift_screen_rejected)
- ``TypeError`` / ``KeyError`` -> 422 (inksift_invalid_input)
- anything else -> 424 (inksift_screen_failed)

So ``InkSiftInputError`` subclasses ``ValueError`` (rejected input is a 400), while
runtime failures subclass ``RuntimeError`` (mapped to 424). Keep this mapping stable.
"""
from __future__ import annotations


class InkSiftError(Exception):
    """Base class for InkSift errors."""


class InkSiftInputError(InkSiftError, ValueError):
    """Caller supplied an unsupported strategy/market/argument (-> HTTP 400)."""


class InkSiftScreenError(InkSiftError, RuntimeError):
    """Screening failed at runtime after data was gathered (-> HTTP 424)."""


class InkSiftHotspotUnavailable(InkSiftError, RuntimeError):
    """Live hotspot source unavailable and no usable cache (-> HTTP 424)."""


__all__ = [
    "InkSiftError",
    "InkSiftInputError",
    "InkSiftScreenError",
    "InkSiftHotspotUnavailable",
]
