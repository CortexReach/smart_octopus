"""Pure price/volume indicators on a standard lowercase-OHLCV DataFrame.

Adapted from liuqiyi ``patterns/first_board_pullback``. Board-aware limit rates:
main board 10%, ChiNext/STAR 20%, Beijing 30%.
"""
from __future__ import annotations

import pandas as pd

from .._symbols import split_symbol


def limit_rate_for(symbol: str) -> float:
    """Daily price-limit rate for the board the symbol trades on."""
    code, exch = split_symbol(symbol)
    if exch == "BJ":
        return 0.30
    if code.startswith(("300", "301", "688")):  # ChiNext / STAR
        return 0.20
    return 0.10


def is_limit_up(prev_close: float, close: float, limit_rate: float = 0.10,
                tol: float = 0.005) -> bool:
    if prev_close is None or prev_close <= 0:
        return False
    return (close / prev_close - 1.0) >= (limit_rate - tol)


def add_indicators(df: pd.DataFrame, ma_period: int = 20, limit_rate: float = 0.10) -> pd.DataFrame:
    """Add prev_close / pct / maN / is_zt (limit-up) / is_first_board columns."""
    out = df.copy()
    out["prev_close"] = out["close"].shift(1)
    out["pct"] = out["close"] / out["prev_close"] - 1.0
    out[f"ma{ma_period}"] = out["close"].rolling(ma_period).mean()
    out["is_zt"] = (out["pct"] >= (limit_rate - 0.005)) & out["prev_close"].notna()
    out["is_first_board"] = out["is_zt"] & ~out["is_zt"].shift(1, fill_value=False)
    return out


__all__ = ["limit_rate_for", "is_limit_up", "add_indicators"]
