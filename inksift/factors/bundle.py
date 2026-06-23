"""Trader fact-bundle: pure computations over a standard OHLCV DataFrame.

Ported from liuqiyi ``analysis/bundle``. These are the transparent factor inputs strategies
score on (price action, lifecycle, market context, sector resonance). All pure & testable.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from .indicators import add_indicators


def _pct(a: float, b: float) -> Optional[float]:
    if b is None or b == 0 or pd.isna(b):
        return None
    return round((a / b - 1.0) * 100, 2)


def compute_price_action(df: pd.DataFrame) -> dict:
    """Recent price behaviour. df needs lowercase OHLCV with ascending DatetimeIndex."""
    close = df["close"]
    vol = df["volume"]
    last = float(close.iloc[-1])

    def ret_n(n: int) -> Optional[float]:
        if len(close) <= n:
            return None
        return _pct(last, float(close.iloc[-1 - n]))

    ma = {p: close.rolling(p).mean().iloc[-1] for p in (5, 10, 20, 60)}
    dist = {p: (_pct(last, float(ma[p])) if not pd.isna(ma[p]) else None) for p in ma}

    vol_ratio = None
    if len(vol) >= 6:
        base = float(vol.iloc[-6:-1].mean())
        if base > 0:
            vol_ratio = round(float(vol.iloc[-1]) / base, 2)

    win = close.iloc[-60:] if len(close) >= 60 else close
    hi, lo = float(win.max()), float(win.min())
    pos = round((last - lo) / (hi - lo) * 100, 2) if hi > lo else 100.0

    return {
        "last_close": round(last, 4),
        "ret_1d": ret_n(1), "ret_5d": ret_n(5), "ret_20d": ret_n(20), "ret_60d": ret_n(60),
        "vol_ratio": vol_ratio,
        "dist_ma5": dist[5], "dist_ma10": dist[10], "dist_ma20": dist[20], "dist_ma60": dist[60],
        "high_60d": round(hi, 4), "low_60d": round(lo, 4),
        "pos_in_60d_high_low": pos,
    }


def compute_lifecycle(df: pd.DataFrame, lookback: int = 60, limit_rate: float = 0.10) -> dict:
    """Lifecycle cues: recent limit-up/first-board, pullback & shrink since last move."""
    ind = add_indicators(df, ma_period=20, limit_rate=limit_rate)
    recent = ind.iloc[-lookback:] if len(ind) >= lookback else ind

    had_zt = bool(recent["is_zt"].any())
    had_fb = bool(recent["is_first_board"].any())

    last_fb_date = None
    pullback = None
    shrinking = None
    days_since = None

    fb_rows = recent.index[recent["is_first_board"].fillna(False).to_numpy()]
    if len(fb_rows) > 0:
        last_fb_date = fb_rows[-1]
        fb_close = float(ind.loc[last_fb_date, "close"])
        fb_vol = float(ind.loc[last_fb_date, "volume"])
        after = ind.loc[ind.index > last_fb_date]
        last_close = float(ind["close"].iloc[-1])
        days_since = int(len(after))
        pullback = round((last_close / fb_close - 1.0) * 100, 2)
        if len(after) > 0 and fb_vol > 0:
            shrinking = bool(float(after["volume"].mean()) < fb_vol)

    return {
        "had_limit_up_60d": had_zt,
        "had_first_board_60d": had_fb,
        "last_first_board_date": (last_fb_date.strftime("%Y-%m-%d") if last_fb_date is not None else None),
        "days_since_last_move": days_since,
        "pullback_since_last_move_pct": pullback,
        "is_shrinking_since_move": shrinking,
    }


def compute_market_context(df: pd.DataFrame, regime: Optional[str] = None) -> dict:
    """Index (000001.SH) regime context. Self-contained regime fallback if not provided."""
    close = df["close"]
    last = float(close.iloc[-1])

    def ret_n(n: int) -> Optional[float]:
        if len(close) <= n:
            return None
        return _pct(last, float(close.iloc[-1 - n]))

    ma = {p: close.rolling(p).mean().iloc[-1] for p in (20, 60, 200)}
    above = {p: (bool(last > float(ma[p])) if not pd.isna(ma[p]) else None) for p in ma}

    if regime is None:
        m200 = ma[200]
        if pd.isna(m200) or m200 <= 0:
            regime = None
        else:
            ratio = last / float(m200) - 1.0
            regime = "range" if abs(ratio) <= 0.02 else ("bull" if ratio > 0 else "bear")

    r20 = ret_n(20)
    trend = "数据不足"
    if r20 is not None:
        trend = "近20日上行" if r20 >= 3 else ("近20日下行" if r20 <= -3 else "近20日震荡")
        if above.get(20) is False and r20 > -3:
            trend += "(已跌破MA20)"

    return {
        "index": "000001.SH", "last_index": round(last, 2),
        "ret_5d": ret_n(5), "ret_20d": r20,
        "above_ma20": above[20], "above_ma60": above[60], "above_ma200": above[200],
        "regime": regime, "trend_20d": trend,
    }


def compute_sector_stats(zt_df: pd.DataFrame, industry: Optional[str] = None) -> dict:
    """Whole-market limit-up sentiment + a given industry's resonance from the zt pool."""
    total = int(len(zt_df))
    boards = pd.to_numeric(zt_df.get("连板数"), errors="coerce").fillna(1).astype(int) if total else pd.Series([], dtype=int)
    max_streak = int(boards.max()) if total > 0 else 0
    ladder = {int(k): int(v) for k, v in boards.value_counts().sort_index(ascending=False).items()} if total else {}

    sector_count = None
    sector_resonance = None
    if industry is not None and total:
        ind_col = zt_df.get("所属行业")
        sector_count = int((ind_col == industry).sum()) if ind_col is not None else 0
        sector_resonance = bool(sector_count >= 2)

    return {
        "market_zt_count": total,
        "max_board_streak": max_streak,
        "board_ladder": ladder,
        "candidate_industry": industry,
        "sector_zt_count": sector_count,
        "sector_resonance": sector_resonance,
    }


__all__ = [
    "compute_price_action", "compute_lifecycle",
    "compute_market_context", "compute_sector_stats",
]
