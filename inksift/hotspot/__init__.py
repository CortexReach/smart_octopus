"""Hotspot discovery — temporal scoring + resilience over an injected provider.

The host (smart_octopus) injects its ``OctopusEastMoneyHotspotProvider`` (exposing
``hotspot_rows(top)`` / ``hotspot_detail(topic)``). When no such provider is given, we fall
back to akshare concept boards. This module adds: normalization, history-based
trend/persistence/stage scoring, and degradation to a fallback cache.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import history as _history
from .scoring import score_hotspots


class HotspotList(list):
    """A list of hotspot dicts carrying resilience metadata as attributes."""

    def __init__(self, rows: Optional[List[Dict[str, Any]]] = None) -> None:
        super().__init__(rows or [])
        self.source_errors: List[str] = []
        self.provider_used: str = ""
        self.fallback_used: bool = False
        self.stale: bool = False
        self.stale_age_hours: Optional[float] = None


def _f(v) -> Optional[float]:
    try:
        f = float(v)
        return f if f == f else None
    except (TypeError, ValueError):
        return None


def _normalize_row(r: Dict[str, Any]) -> Dict[str, Any]:
    """Map an arbitrary provider/akshare row to the contract element shape."""
    topic = r.get("topic") or r.get("name") or r.get("板块名称") or r.get("theme") or ""
    change = _f(r.get("change_pct")) if r.get("change_pct") is not None else _f(r.get("涨跌幅"))
    leaders = r.get("leaders") or r.get("领涨股票") or r.get("leader") or []
    if isinstance(leaders, str):
        leaders = [leaders] if leaders else []
    sample = r.get("sample_stock_count") or r.get("up_count") or r.get("上涨家数") or 0
    sample_count = int(_f(sample) or 0)
    heat = _f(r.get("heat_score"))
    if heat is None:
        heat = _f(r.get("heat"))
    if heat is None:
        # No provider heat (e.g. akshare concept boards): derive a breadth-aware proxy from
        # momentum + participation rather than raw change_pct, matching the provider's heuristic.
        ch = max(change or 0.0, 0.0)
        heat = round(min(99.0, max(1.0, ch * 9.0 + sample_count / 120.0)), 2)
    return {
        "topic": str(topic), "name": str(r.get("name") or topic),
        "heat_score": heat if heat is not None else 0.0,
        "change_pct": change if change is not None else 0.0,
        "leaders": [str(x) for x in (leaders if isinstance(leaders, list) else [leaders]) if x],
        "sample_stock_count": sample_count,
    }


def _raw_rows(provider: Any, top: int, errors: List[str]) -> tuple[List[Dict[str, Any]], str]:
    # 1) injected provider with hotspot_rows
    if provider is not None and hasattr(provider, "hotspot_rows"):
        try:
            rows = provider.hotspot_rows(top=max(top * 2, top))
            return [dict(r) for r in (rows or [])], type(provider).__name__
        except Exception as exc:  # noqa: BLE001
            errors.append(f"provider.hotspot_rows: {type(exc).__name__}: {str(exc)[:140]}")
    # 2) akshare concept boards fallback
    try:
        from ..feed import akshare_aux
        from ..feed.degrade import SourceErrors
        se = SourceErrors()
        df = akshare_aux.concept_boards(errors=se)
        errors.extend(se.as_list())
        if df is not None and not df.empty:
            return df.to_dict("records"), "akshare_concept"
    except Exception as exc:  # noqa: BLE001
        errors.append(f"akshare concept_boards: {type(exc).__name__}: {str(exc)[:140]}")
    return [], "none"


def discover_hotspots(provider: Any = None, top: int = 12, history_path: Any = None,
                      fallback_cache_path: Any = None) -> HotspotList:
    """Return ranked, temporally-scored hotspots; degrade to cache on live failure."""
    top = max(1, min(int(top or 12), 50))
    errors: List[str] = []
    raw, provider_used = _raw_rows(provider, top, errors)

    if not raw:
        payload, age = _history.load_cache(fallback_cache_path)
        result = HotspotList(payload if isinstance(payload, list) else [])
        result.source_errors = errors
        result.provider_used = provider_used
        if payload:
            result.fallback_used = True
            result.stale = True
            result.stale_age_hours = age
        return result

    rows = [_normalize_row(r) for r in raw]
    history = _history.read_history(history_path)
    scored = score_hotspots(rows, history)
    _history.append_history(history_path, scored)
    scored.sort(key=lambda r: (r.get("heat_score") or 0.0), reverse=True)
    selected = scored[:top]
    _history.save_cache(fallback_cache_path, selected)

    result = HotspotList(selected)
    result.source_errors = errors
    result.provider_used = provider_used
    return result


def _normalize_detail(raw: Dict[str, Any], topic: str) -> Dict[str, Any]:
    summary = raw.get("summary") if isinstance(raw.get("summary"), dict) else {}
    stocks = raw.get("stocks") or raw.get("leader_stocks") or []
    return {
        "summary": {
            "topic": topic, "name": summary.get("name", topic),
            "heat_score": _f(summary.get("heat_score")),
            "stage": summary.get("stage", ""),
            "leaders": summary.get("leaders", []),
            "quality_status": summary.get("quality_status", "available"),
        },
        "stocks": stocks,
        "leader_stocks": raw.get("leader_stocks") or stocks,
        "timeline": raw.get("timeline") or [],
        "route": raw.get("route") or [],
    }


def get_hotspot_detail(topic: str, provider: Any = None, top_stocks: int = 30,
                       history_path: Any = None, fallback_cache_path: Any = None) -> Dict[str, Any]:
    """Return a hotspot's detail (summary + member stocks + timeline)."""
    topic = str(topic or "").strip()
    # 1) injected provider with hotspot_detail
    if provider is not None and hasattr(provider, "hotspot_detail"):
        try:
            raw = provider.hotspot_detail(topic)
            if isinstance(raw, dict):
                return _normalize_detail(raw, topic)
        except Exception:  # noqa: BLE001 - fall through to akshare
            pass
    # 2) akshare concept constituents fallback
    stocks: List[Dict[str, Any]] = []
    try:
        from ..feed import akshare_aux
        from ..feed.degrade import SourceErrors
        se = SourceErrors()
        df = akshare_aux.concept_constituents(topic, errors=se)
        if df is not None and not df.empty:
            df = df.sort_values("change_pct", ascending=False) if "change_pct" in df.columns else df
            for i, (_, r) in enumerate(df.head(top_stocks).iterrows()):
                d = r.to_dict()
                stocks.append({
                    "code": str(d.get("code", "")), "name": str(d.get("name", "")),
                    "role": "leader" if i < 3 else "member",
                    "change_pct": _f(d.get("change_pct")), "amount": _f(d.get("amount")),
                    "turnover_rate": _f(d.get("turnover")), "volume_ratio": _f(d.get("volume_ratio")),
                })
    except Exception:  # noqa: BLE001
        pass
    heat = None
    if stocks:
        vals = [s["change_pct"] for s in stocks if s.get("change_pct") is not None]
        heat = round(sum(vals) / len(vals), 2) if vals else None
    return {
        "summary": {
            "topic": topic, "name": topic, "heat_score": heat,
            "stage": "", "leaders": [s["name"] for s in stocks[:3]],
            "quality_status": "available" if stocks else "unavailable",
        },
        "stocks": stocks, "leader_stocks": stocks[:3], "timeline": [], "route": [],
    }


__all__ = ["discover_hotspots", "get_hotspot_detail", "HotspotList"]
