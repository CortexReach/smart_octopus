"""``inksift.daily.fetch_daily_history`` — daily OHLCV provider.

The host (smart_octopus) monkey-patches this at runtime to serve its own cached data first,
falling back to this default implementation (akshare). Returns a DataFrame with columns
``[date, open, high, low, close, volume, amount]`` (date as a column, ascending).
"""
from __future__ import annotations

import pandas as pd

from ._symbols import canonical
from .feed import akshare_aux
from .feed.degrade import SourceErrors


def fetch_daily_history(code: str, lookback_days: int = 120, source: str = "akshare",
                        retries: int = 2) -> pd.DataFrame:
    """Default daily-history fetch via akshare. Empty DataFrame on failure (never raises)."""
    errors = SourceErrors()
    df = akshare_aux.daily_history(code, count=max(int(lookback_days), 20),
                                   adjust="qfq", errors=errors)
    if df is None or df.empty:
        out = pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume", "amount"])
        out.attrs["source"] = f"{source}:empty"
        out.attrs["errors"] = errors.as_list()
        return out
    out = df.reset_index().rename(columns={"datetime": "date"})
    cols = [c for c in ("date", "open", "high", "low", "close", "volume", "amount") if c in out.columns]
    out = out[cols]
    out.attrs["source"] = source
    out.attrs["symbol"] = canonical(code)
    return out


__all__ = ["fetch_daily_history"]
