"""Strategy: 异动后缩量洗盘回踩 (post-anomaly shrink/pullback recall).

Adapted from liuqiyi ``analysis/screen.post_anomaly_pullback``. Finds names that had a
recent limit-up (anomaly) and have since pulled back on shrinking volume while holding MA20
— a wash, not a collapse. Recall only; the host does the deep judgment.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd

from .._symbols import canonical, code6
from ..factors.indicators import add_indicators, limit_rate_for
from ..feed import Feed
from ..feed.universe import select_universe
from ..schemas import Candidate, StrategyInfo
from .base import Strategy, register

_UNIVERSE_CAP = 150
_KLINE_COUNT = 130


def post_anomaly_pullback(df: pd.DataFrame, *, symbol: str, recent: int = 40,
                          ma_period: int = 20) -> Optional[dict]:
    if len(df) < ma_period + recent:
        return None
    d = add_indicators(df, ma_period=ma_period, limit_rate=limit_rate_for(symbol))
    window = d.iloc[-recent:]
    zt_days = window.index[window["is_zt"].fillna(False)]
    if len(zt_days) == 0:
        return None
    last_zt = zt_days[-1]
    zt_high = float(d.loc[last_zt, "close"])
    cur = d.iloc[-1]
    ma = cur[f"ma{ma_period}"]
    if pd.isna(ma) or zt_high <= 0:
        return None
    pullback = float(cur["close"]) / zt_high - 1.0
    days_since = len(d) - 1 - d.index.get_loc(last_zt)
    if not (-0.25 <= pullback <= 0.03 and cur["close"] >= ma):
        return None
    zt_vol = float(d.loc[last_zt, "volume"])
    vol_ratio = float(window["volume"].iloc[-5:].mean()) / zt_vol if zt_vol > 0 else 1.0
    score = (1 - abs(pullback)) + (1 - min(vol_ratio, 1)) + (0.5 if days_since <= 15 else 0)
    return {
        "last_zt": last_zt.date().isoformat(),
        "days_since_zt": int(days_since),
        "pullback": round(pullback, 4),
        "vol_ratio": round(float(vol_ratio), 3),
        "zt_in_window": int(len(zt_days)),
        "score": round(float(score), 3),
    }


class AnomalyPullbackStrategy(Strategy):
    meta = StrategyInfo(
        id="anomaly_pullback",
        name="异动洗盘回踩",
        title="异动后缩量洗盘回踩",
        description="近期出现涨停异动后，缩量回踩且仍站稳 MA20（洗盘而非破位）的标的召回。",
        category="price_action",
        tags=["price_action", "pullback", "wash", "limit_up"],
    )

    def generate(self, feed: Feed, *, market: str = "cn", max_results: int = 20,
                 warnings: List[str] | None = None) -> List[Candidate]:
        warnings = warnings if warnings is not None else []
        symbols, _, _ = select_universe(feed, max_symbols=_UNIVERSE_CAP)
        if not symbols:
            warnings.append("anomaly_pullback: empty universe (snapshot unavailable)")
            return []

        snap = feed.spot_snapshot()
        rows: Dict[str, dict] = {}
        if snap is not None and not snap.empty:
            rows = {r["code"]: r for r in snap.to_dict("records")}

        panel = feed.daily_history_batch(symbols, count=_KLINE_COUNT)
        hits: List[Candidate] = []
        for sym, df in panel.items():
            res = post_anomaly_pullback(df, symbol=sym)
            if not res:
                continue
            c6 = code6(sym)
            row = rows.get(c6, {})
            hits.append(Candidate(
                code=canonical(sym),
                name=str(row.get("name", "")),
                screen_score=res["score"],
                reason=(f"近{res['days_since_zt']}日前异动涨停后回踩 {res['pullback']:.0%}，"
                        f"5日均量/异动量 {res['vol_ratio']:.2f}（缩量洗盘），仍站 MA20"),
                price=row.get("price"),
                change_pct=row.get("change_pct"),
                amount=row.get("amount"),
                industry="",
                factor_scores={
                    "pullback": res["pullback"],
                    "vol_ratio": res["vol_ratio"],
                    "days_since_zt": res["days_since_zt"],
                    "zt_in_window": res["zt_in_window"],
                },
                raw=res,
            ))

        hits.sort(key=lambda c: c.screen_score, reverse=True)
        for i, c in enumerate(hits[:max_results], start=1):
            c.rank = i
        return hits[:max_results]


register(AnomalyPullbackStrategy())

__all__ = ["AnomalyPullbackStrategy", "post_anomaly_pullback"]
