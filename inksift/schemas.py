"""Data shapes returned across the contract surface.

These dataclasses serialise to exactly the dict keys smart_octopus reads in
``_normalize_candidates`` and ``screen()`` (see inksift_service.py). Adding fields is safe;
renaming/removing the documented keys is a breaking change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


def _clean(value: Any) -> Any:
    """Drop NaN/inf so the host's JSON serialiser stays happy."""
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
    return value


@dataclass
class Candidate:
    """A single screening candidate. ``code`` is the only required field."""

    code: str
    name: str = ""
    rank: int = 0
    # Mechanical screen score (transparent, deterministic).
    screen_score: float = 0.0
    # Final score after optional LLM re-ranking (defaults to screen_score).
    final_score: Optional[float] = None
    reason: str = ""
    ranking_reason: str = ""
    risk_level: str = ""          # "low" | "medium" | "high" | ""
    risk_flags: List[str] = field(default_factory=list)
    # Market snapshot fields (best-effort).
    price: Optional[float] = None
    change_pct: Optional[float] = None
    amount: Optional[float] = None
    industry: str = ""
    # Per-factor sub-scores for transparency, e.g. {"pullback": 0.8, "shrink": 0.6}.
    factor_scores: Dict[str, Any] = field(default_factory=dict)
    # Optional LLM enrichment (only set when use_llm and a model is available).
    llm_score: Optional[float] = None
    llm_confidence: Optional[float] = None
    llm_sector: str = ""
    llm_theme: str = ""
    llm_tags: List[str] = field(default_factory=list)
    llm_thesis: str = ""
    llm_catalysts: List[str] = field(default_factory=list)
    llm_risks: List[str] = field(default_factory=list)
    llm_watch_items: List[str] = field(default_factory=list)
    llm_invalidators: List[str] = field(default_factory=list)
    llm_style_fit: str = ""
    # Raw passthrough for debugging / host enrichment.
    raw: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        score = self.final_score if self.final_score is not None else self.screen_score
        return {
            "code": self.code,
            "name": self.name,
            "rank": self.rank,
            "score": _clean(score),
            "final_score": _clean(self.final_score if self.final_score is not None else score),
            "screen_score": _clean(self.screen_score),
            "reason": self.reason or self.ranking_reason,
            "ranking_reason": self.ranking_reason or self.reason,
            "risk_level": self.risk_level,
            "risk_flags": list(self.risk_flags),
            "price": _clean(self.price),
            "change_pct": _clean(self.change_pct),
            "amount": _clean(self.amount),
            "industry": self.industry,
            "factor_scores": {k: _clean(v) for k, v in self.factor_scores.items()},
            "llm_score": _clean(self.llm_score),
            "llm_confidence": _clean(self.llm_confidence),
            "llm_sector": self.llm_sector,
            "llm_theme": self.llm_theme,
            "llm_tags": list(self.llm_tags),
            "llm_thesis": self.llm_thesis,
            "llm_catalysts": list(self.llm_catalysts),
            "llm_risks": list(self.llm_risks),
            "llm_watch_items": list(self.llm_watch_items),
            "llm_invalidators": list(self.llm_invalidators),
            "llm_style_fit": self.llm_style_fit,
            "raw": self.raw,
        }


@dataclass
class StrategyInfo:
    """Metadata entry returned by ``list_strategies()``."""

    id: str
    name: str
    title: str = ""
    description: str = ""
    category: str = ""
    tags: List[str] = field(default_factory=list)
    market_scope: List[str] = field(default_factory=lambda: ["cn"])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "title": self.title or self.name,
            "description": self.description,
            "category": self.category,
            "tags": list(self.tags),
            "market_scope": list(self.market_scope),
            "market": "cn",
        }


@dataclass
class ScreenResult:
    """Full result of ``screen()`` — serialises to the keys the host reads."""

    candidates: List[Candidate]
    strategy: str
    market: str = "cn"
    run_id: str = ""
    snapshot_count: int = 0
    snapshot_source: str = ""
    after_filter_count: int = 0
    llm_ranked: bool = False
    llm_market_view: str = ""
    llm_selection_logic: str = ""
    llm_portfolio_risk: str = ""
    llm_coverage: Optional[int] = None
    llm_parse_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    source_errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "candidates": [c.to_dict() for c in self.candidates],
            "strategy": self.strategy,
            "market": self.market,
            "run_id": self.run_id,
            "snapshot_count": self.snapshot_count,
            "snapshot_source": self.snapshot_source,
            "after_filter_count": self.after_filter_count,
            "llm_ranked": self.llm_ranked,
            "llm_market_view": self.llm_market_view,
            "llm_selection_logic": self.llm_selection_logic,
            "llm_portfolio_risk": self.llm_portfolio_risk,
            "llm_coverage": self.llm_coverage,
            "llm_parse_errors": list(self.llm_parse_errors),
            "warnings": list(self.warnings),
            "source_errors": list(self.source_errors),
        }


__all__ = ["Candidate", "StrategyInfo", "ScreenResult"]
