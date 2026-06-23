"""Strategy protocol + registry.

A Strategy turns a ``Feed`` into a ranked list of mechanical ``Candidate`` objects.
LLM re-ranking (if enabled) happens later in ``octopus_adapter.screen``, not here.
"""
from __future__ import annotations

from typing import Dict, List

from ..errors import InkSiftInputError
from ..feed import Feed
from ..schemas import Candidate, StrategyInfo


class Strategy:
    """Base class. Subclasses set ``meta`` and implement ``generate``."""

    meta: StrategyInfo

    def generate(self, feed: Feed, *, market: str = "cn", max_results: int = 20,
                 warnings: List[str] | None = None) -> List[Candidate]:
        raise NotImplementedError

    @property
    def snapshot_source_hint(self) -> str:
        return ""


_REGISTRY: Dict[str, Strategy] = {}


def register(strategy: Strategy) -> Strategy:
    _REGISTRY[strategy.meta.id] = strategy
    return strategy


def get_strategy(strategy_id: str) -> Strategy:
    strat = _REGISTRY.get(str(strategy_id))
    if strat is None:
        valid = ", ".join(sorted(_REGISTRY)) or "(none registered)"
        raise InkSiftInputError(f"未知策略 '{strategy_id}'，可用策略：{valid}")
    return strat


def all_strategies() -> List[Strategy]:
    return list(_REGISTRY.values())


__all__ = ["Strategy", "register", "get_strategy", "all_strategies"]
