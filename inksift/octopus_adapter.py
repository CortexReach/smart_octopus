"""InkSift integration contract surface consumed by smart_octopus.

Functions:
- ``get_status()``        -> health/version/capability dict
- ``list_strategies()``   -> strategy metadata list
- ``screen(strategy, market, max_results, use_llm, context)`` -> screen result dict
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from . import CONTRACT_VERSION, SUPPORTED_MARKETS, __version__
from .errors import InkSiftInputError
from .feed import Feed
from .schemas import ScreenResult
from . import strategies as _strategies  # noqa: F401  (populates the registry on import)
from .strategies.base import all_strategies, get_strategy

_DEFAULT_MAX_RESULTS = 20


def get_status() -> Dict[str, Any]:
    return {
        "available": True,
        "contract_version": CONTRACT_VERSION,
        "version": __version__,
        "strategy_count": len(all_strategies()),
        "supported_markets": list(SUPPORTED_MARKETS),
    }


def list_strategies() -> List[Dict[str, Any]]:
    return [s.meta.to_dict() for s in all_strategies()]


def _normalize_market(market: Optional[str]) -> str:
    m = str(market or "cn").strip().lower()
    if m not in SUPPORTED_MARKETS:
        raise InkSiftInputError(f"暂不支持的市场 '{market}'，目前仅支持：{', '.join(SUPPORTED_MARKETS)}")
    return m


def screen(strategy: str, market: str = "cn", max_results: Optional[int] = None,
           use_llm: bool = False, context: Optional[Dict[str, Any]] = None,
           **kwargs: Any) -> Dict[str, Any]:
    """Run a screening strategy and return the contract result dict.

    Raises ``InkSiftInputError`` (-> host 400) for unknown strategy/market.
    """
    market = _normalize_market(market)
    if max_results is None:
        max_results = kwargs.get("max_output") or _DEFAULT_MAX_RESULTS
    max_results = max(1, min(int(max_results), 100))

    strat = get_strategy(strategy)  # raises InkSiftInputError if unknown
    feed = Feed(context)
    warnings: List[str] = []

    candidates = strat.generate(feed, market=market, max_results=max_results, warnings=warnings)

    result = ScreenResult(
        candidates=candidates,
        strategy=strat.meta.id,
        market=market,
        run_id=uuid.uuid4().hex,
        snapshot_count=feed.snapshot_count,
        snapshot_source=feed.snapshot_source or strat.snapshot_source_hint,
        after_filter_count=len(candidates),
        warnings=warnings,
        source_errors=feed.errors.as_list(),
    )

    # Optional LLM re-ranking. Runs when a backend is usable (host API model OR claude CLI).
    if use_llm:
        from .llm.bridge import llm_available
        if llm_available(context):
            try:
                from .llm.rank import rank_candidates
                rank_candidates(result, context, feed=feed)
            except Exception as exc:  # noqa: BLE001 - LLM is best-effort enrichment
                result.warnings.append(f"llm_rank_skipped: {type(exc).__name__}: {str(exc)[:120]}")

    return result.to_dict()


__all__ = ["get_status", "list_strategies", "screen"]
