"""Auxiliary A-share data via akshare (free, no key) — universe snapshot, limit-up
pool, dragon-tiger board, concept boards, and per-stock daily history fallback.

Every function degrades gracefully: a network/proxy failure returns an empty frame plus
a recorded note rather than raising. akshare is imported lazily so importing this module
never requires akshare to be installed.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd

from .._symbols import code6, infer_exchange
from .degrade import SourceErrors, safe_call


def _ak():
    import akshare as ak  # lazy import
    return ak


def spot_snapshot(errors: Optional[SourceErrors] = None) -> pd.DataFrame:
    """Whole-market A-share spot snapshot (one call, ~5000 rows).

    Returns a normalised frame with columns: code, name, price, change_pct, amount,
    turnover, volume_ratio, total_mktcap, float_mktcap, pct_60d, pct_ytd, symbol.
    """
    df = safe_call(lambda: _ak().stock_zh_a_spot_em(), what="akshare spot_em",
                   errors=errors, retries=2)
    if df is None or df.empty:
        return pd.DataFrame()
    rename = {
        "代码": "code", "名称": "name", "最新价": "price", "涨跌幅": "change_pct",
        "成交额": "amount", "换手率": "turnover", "量比": "volume_ratio",
        "总市值": "total_mktcap", "流通市值": "float_mktcap",
        "60日涨跌幅": "pct_60d", "年初至今涨跌幅": "pct_ytd",
    }
    out = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
    keep = [c for c in rename.values() if c in out.columns]
    out = out[keep].copy()
    out["code"] = out["code"].astype(str).str.zfill(6)
    out["symbol"] = out["code"].map(lambda c: f"{c}.{infer_exchange(c)}")
    for col in ("price", "change_pct", "amount", "turnover", "volume_ratio",
                "total_mktcap", "float_mktcap", "pct_60d", "pct_ytd"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def zt_pool(date: Optional[str] = None, errors: Optional[SourceErrors] = None,
            lookback_days: int = 8) -> pd.DataFrame:
    """Most recent limit-up pool (东财涨停池). Walks back up to ``lookback_days`` to find
    a trading day with data. Columns include 代码/名称/连板数/所属行业/涨停统计."""
    def fetch() -> pd.DataFrame:
        ak = _ak()
        if date:
            return ak.stock_zt_pool_em(date=date)
        for back in range(0, lookback_days):
            d = (pd.Timestamp.today() - pd.Timedelta(days=back)).strftime("%Y%m%d")
            df = ak.stock_zt_pool_em(date=d)
            if df is not None and not df.empty:
                df = df.copy()
                df["_as_of"] = d
                return df
        return pd.DataFrame()

    df = safe_call(fetch, what="akshare zt_pool_em", errors=errors, retries=3)
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    if "代码" in out.columns:
        out["代码"] = out["代码"].astype(str).str.zfill(6)
    return out


def daily_history(symbol: str, count: int = 130, adjust: str = "qfq",
                  errors: Optional[SourceErrors] = None) -> pd.DataFrame:
    """Per-stock daily OHLCV via akshare (fallback for Tickflow). Returns the standard
    lowercase OHLCV frame with a DatetimeIndex (ascending)."""
    c = code6(symbol)
    end = pd.Timestamp.today()
    start = end - pd.Timedelta(days=int(count * 1.8) + 40)  # calendar pad for non-trading days

    def fetch() -> pd.DataFrame:
        return _ak().stock_zh_a_hist(
            symbol=c, period="daily",
            start_date=start.strftime("%Y%m%d"), end_date=end.strftime("%Y%m%d"),
            adjust={"forward": "qfq", "backward": "hfq", "none": ""}.get(adjust, adjust),
        )

    df = safe_call(fetch, what=f"akshare hist {c}", errors=errors, retries=2)
    if df is None or df.empty:
        return pd.DataFrame()
    rename = {"日期": "date", "开盘": "open", "收盘": "close", "最高": "high",
              "最低": "low", "成交量": "volume", "成交额": "amount", "换手率": "turnover"}
    out = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
    if "date" not in out.columns:
        return pd.DataFrame()
    out["date"] = pd.to_datetime(out["date"])
    out = out.set_index("date").sort_index()
    out.index.name = "datetime"
    for col in ("open", "high", "low", "close", "volume", "amount"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    out["symbol"] = f"{c}.{infer_exchange(c)}"
    return out.tail(count)


def concept_boards(errors: Optional[SourceErrors] = None) -> pd.DataFrame:
    """East Money concept boards with daily change% and leader — hotspot raw rows.
    Columns normalised to: name, change_pct, amount, up_count, leader, leader_change_pct."""
    df = safe_call(lambda: _ak().stock_board_concept_name_em(), what="akshare concept_name_em",
                   errors=errors, retries=2)
    if df is None or df.empty:
        return pd.DataFrame()
    rename = {
        "板块名称": "name", "涨跌幅": "change_pct", "总市值": "total_mktcap",
        "上涨家数": "up_count", "下跌家数": "down_count", "成交额": "amount",
        "领涨股票": "leader", "领涨股票-涨跌幅": "leader_change_pct",
        "换手率": "turnover",
    }
    out = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
    keep = [c for c in rename.values() if c in out.columns]
    out = out[keep].copy()
    for col in ("change_pct", "amount", "up_count", "down_count", "leader_change_pct", "turnover"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


def concept_constituents(board_name: str, errors: Optional[SourceErrors] = None) -> pd.DataFrame:
    """Constituent stocks of a concept board (for hotspot detail)."""
    def fetch() -> pd.DataFrame:
        return _ak().stock_board_concept_cons_em(symbol=board_name)

    df = safe_call(fetch, what=f"akshare concept_cons_em {board_name}", errors=errors, retries=2)
    if df is None or df.empty:
        return pd.DataFrame()
    rename = {"代码": "code", "名称": "name", "最新价": "price", "涨跌幅": "change_pct",
              "成交额": "amount", "换手率": "turnover", "量比": "volume_ratio"}
    out = df.rename(columns={k: v for k, v in rename.items() if k in df.columns})
    keep = [c for c in rename.values() if c in out.columns]
    out = out[keep].copy()
    if "code" in out.columns:
        out["code"] = out["code"].astype(str).str.zfill(6)
    for col in ("price", "change_pct", "amount", "turnover", "volume_ratio"):
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


__all__ = [
    "spot_snapshot", "zt_pool", "daily_history", "concept_boards", "concept_constituents",
]
