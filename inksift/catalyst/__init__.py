"""Event/news-driven catalyst engine (strong-catalyst stock selection).

Deterministic pieces ported from the liuqiyi catalyst workflow:
- ``scoring``: the 13-category event-scoring matrix
- ``safety``: sector/stock safety gates
- ``news``: akshare news fetch + source whitelist

Semantic news -> structured event classification is delegated to the LLM bridge
(``inksift.llm``) when available, with a keyword heuristic fallback.
"""
from __future__ import annotations

from .scoring import CatalystEvent, ScoreResult, score_event
from .safety import SafetyResult, assess_safety

__all__ = ["CatalystEvent", "ScoreResult", "score_event", "SafetyResult", "assess_safety"]
