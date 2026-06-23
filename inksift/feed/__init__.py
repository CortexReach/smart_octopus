"""Unified data feed for InkSift strategies.

Resolution order for per-stock data: host-injected ``context["octopus"]`` callbacks first
(so the screen reuses smart_octopus's own data layer / caches), then Tickflow, then akshare.
All access goes through one ``Feed`` instance that accumulates ``source_errors``.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

import pandas as pd

from .._symbols import canonical, code6
from . import akshare_aux
from .degrade import SourceErrors, safe_call


def _normalize_ohlcv(df: Any, symbol: str) -> pd.DataFrame:
    """Coerce an arbitrary OHLCV frame (date column or DatetimeIndex) to the standard
    lowercase, ascending-DatetimeIndex shape used everywhere downstream."""
    if df is None or not hasattr(df, "empty") or df.empty:
        return pd.DataFrame()
    out = df.copy()
    cn = {"日期": "date", "开盘": "open", "收盘": "close", "最高": "high",
          "最低": "low", "成交量": "volume", "成交额": "amount"}
    out = out.rename(columns={k: v for k, v in cn.items() if k in out.columns})
    out = out.rename(columns={c: str(c).lower() for c in out.columns})
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"])
        out = out.set_index("date")
    elif not isinstance(out.index, pd.DatetimeIndex):
        try:
            out.index = pd.to_datetime(out.index)
        except Exception:
            return pd.DataFrame()
    out.index.name = "datetime"
    needed = {"open", "high", "low", "close", "volume"}
    if not needed.issubset(out.columns):
        return pd.DataFrame()
    for col in ("open", "high", "low", "close", "volume", "amount"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    out["symbol"] = canonical(symbol)
    return out.sort_index()


class Feed:
    """Per-screen data access with graceful degradation."""

    def __init__(self, context: Optional[Dict[str, Any]] = None) -> None:
        self.errors = SourceErrors()
        self._ctx = context or {}
        self._octopus = (self._ctx.get("octopus") or {}) if isinstance(self._ctx, dict) else {}
        self._tf_client: Any = None
        self._tf_tried = False
        self._spot: Optional[pd.DataFrame] = None
        self._hist_cache: Dict[str, pd.DataFrame] = {}
        # Snapshot metadata surfaced in the screen result.
        self.snapshot_count: int = 0
        self.snapshot_source: str = ""

    @property
    def context(self) -> Dict[str, Any]:
        """The host-injected context dict (``{"octopus": {...}, "llm": {...}}``)."""
        return self._ctx if isinstance(self._ctx, dict) else {}

    # -- injected callback helpers ------------------------------------------------
    def _octopus_fn(self, name: str) -> Optional[Callable]:
        fn = self._octopus.get(name) if isinstance(self._octopus, dict) else None
        return fn if callable(fn) else None

    # -- tickflow -----------------------------------------------------------------
    def _tickflow(self):
        if not self._tf_tried:
            self._tf_tried = True
            try:
                from .tickflow import TickflowClient
                self._tf_client = TickflowClient()
            except Exception as exc:  # noqa: BLE001
                self.errors.record("tickflow init", exc)
                self._tf_client = None
        return self._tf_client

    # -- public data API ----------------------------------------------------------
    def daily_history(self, symbol: str, count: int = 130, period: str = "1d") -> pd.DataFrame:
        sym = canonical(symbol)
        cache_key = f"{sym}:{period}:{count}"
        if cache_key in self._hist_cache:
            return self._hist_cache[cache_key]

        df = pd.DataFrame()
        # 1) host-injected daily history (returns (DataFrame, source) or DataFrame)
        if period == "1d":
            fn = self._octopus_fn("get_daily_history")
            if fn is not None:
                res = safe_call(lambda: fn(code6(sym), count), what=f"octopus get_daily_history {sym}",
                                errors=self.errors)
                if isinstance(res, tuple):
                    res = res[0]
                df = _normalize_ohlcv(res, sym)

        # 2) tickflow
        if df.empty:
            client = self._tickflow()
            if client is not None:
                from .tickflow import get_klines
                res = safe_call(lambda: get_klines(sym, period=period, count=count, client=client),
                                what=f"tickflow klines {sym}", errors=self.errors)
                df = _normalize_ohlcv(res, sym)

        # 3) akshare (daily only)
        if df.empty and period == "1d":
            res = akshare_aux.daily_history(sym, count=count, errors=self.errors)
            df = _normalize_ohlcv(res, sym)

        # Only cache successful (non-empty) results so a transient all-source failure
        # doesn't get pinned for the rest of the screen (mirrors daily_history_batch).
        if not df.empty:
            self._hist_cache[cache_key] = df
        return df

    def daily_history_batch(self, symbols: List[str], count: int = 130,
                            period: str = "1d") -> Dict[str, pd.DataFrame]:
        out: Dict[str, pd.DataFrame] = {}
        syms = [canonical(s) for s in symbols]
        client = self._tickflow()
        if client is not None and syms:
            from .tickflow import get_klines_batch
            batch = safe_call(
                lambda: get_klines_batch(syms, period=period, count=count, client=client,
                                         chunk=50, pause=1.1 if len(syms) > 50 else 0.0),
                what="tickflow klines_batch", errors=self.errors, default={})
            for sym, df in (batch or {}).items():
                norm = _normalize_ohlcv(df, sym)
                if not norm.empty:
                    out[canonical(sym)] = norm
        # fill gaps via single-symbol path (octopus/akshare)
        for sym in syms:
            if sym not in out:
                df = self.daily_history(sym, count=count, period=period)
                if not df.empty:
                    out[sym] = df
        return out

    def spot_snapshot(self) -> pd.DataFrame:
        if self._spot is None:
            self._spot = akshare_aux.spot_snapshot(errors=self.errors)
            if self._spot is not None and not self._spot.empty:
                self.snapshot_count = int(len(self._spot))
                self.snapshot_source = "akshare_em"
        return self._spot

    def zt_pool(self, date: Optional[str] = None) -> pd.DataFrame:
        return akshare_aux.zt_pool(date=date, errors=self.errors)

    def concept_boards(self) -> pd.DataFrame:
        return akshare_aux.concept_boards(errors=self.errors)

    def concept_constituents(self, board_name: str) -> pd.DataFrame:
        return akshare_aux.concept_constituents(board_name, errors=self.errors)

    def realtime_quote(self, symbol: str) -> Dict[str, Any]:
        fn = self._octopus_fn("get_realtime_quote")
        if fn is not None:
            res = safe_call(lambda: fn(code6(symbol)), what=f"octopus quote {symbol}", errors=self.errors)
            if isinstance(res, dict):
                return res
        # fall back to the spot snapshot row
        snap = self.spot_snapshot()
        if not snap.empty:
            hit = snap[snap["code"] == code6(symbol)]
            if not hit.empty:
                row = hit.iloc[0].to_dict()
                return {"code": code6(symbol), "name": row.get("name", ""),
                        "price": row.get("price"), "change_pct": row.get("change_pct"),
                        "amount": row.get("amount")}
        return {}

    def candidate_context(self, code: str, name: str = "", **kwargs) -> Dict[str, Any]:
        fn = self._octopus_fn("get_candidate_context")
        if fn is None:
            return {}
        res = safe_call(lambda: fn(code6(code), name, **kwargs),
                        what=f"octopus candidate_context {code}", errors=self.errors)
        return res if isinstance(res, dict) else {}


__all__ = ["Feed"]
