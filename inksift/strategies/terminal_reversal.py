"""Strategy: 末端反转 (量价双缩双平) — large-timeframe terminal-form recall.

Scans weekly K-lines for the post-anomaly "quiet, shrunk, flat" terminal platform that
precedes a reversal. Needs ~quiet+active weekly bars, so it relies on the Tickflow feed
(weekly history); without a key it degrades and records a warning. Recall only.
"""
from __future__ import annotations

from typing import Dict, List

from .._symbols import canonical, code6
from ..factors.terminal import detect_terminal_signal
from ..feed import Feed
from ..feed.universe import select_universe
from ..schemas import Candidate, StrategyInfo
from .base import Strategy, register

_UNIVERSE_CAP = 120
_WEEK_COUNT = 220  # ~4 years of weekly bars

_FORM_LABEL = {
    "double_shrink": "量价双缩（最强）",
    "double_flat": "量价双平",
    "double_flat_weak": "只平未缩（略弱）",
    "breakout_washout_terminal": "破位型末端（需再确认）",
    "price_flat_vol_unstable": "价平量不平（不可介入）",
    "vol_flat_price_drift": "量平价不平（不可介入）",
}


class TerminalReversalStrategy(Strategy):
    meta = StrategyInfo(
        id="terminal_reversal",
        name="末端反转",
        title="末端反转（量价双缩双平）",
        description="大周期（周线）异动主升后出现缩量走平的末端平台，反转预埋点召回；需看图确认真伪。",
        category="price_action",
        tags=["price_action", "terminal", "reversal", "weekly"],
    )

    def generate(self, feed: Feed, *, market: str = "cn", max_results: int = 20,
                 warnings: List[str] | None = None) -> List[Candidate]:
        warnings = warnings if warnings is not None else []
        symbols, _, _ = select_universe(feed, max_symbols=_UNIVERSE_CAP)
        if not symbols:
            warnings.append("terminal_reversal: empty universe (snapshot unavailable)")
            return []

        snap = feed.spot_snapshot()
        rows: Dict[str, dict] = {}
        if snap is not None and not snap.empty:
            rows = {r["code"]: r for r in snap.to_dict("records")}

        panel = feed.daily_history_batch(symbols, count=_WEEK_COUNT, period="1w")
        if not panel:
            warnings.append("terminal_reversal: no weekly K-lines (Tickflow key required for weekly history)")
            return []

        hits: List[Candidate] = []
        for sym, df in panel.items():
            res = detect_terminal_signal(df, period="1w")
            if not res:
                continue
            c6 = code6(sym)
            row = rows.get(c6, {})
            label = _FORM_LABEL.get(res["form"], res["form"])
            flags = []
            if res.get("high_risk"):
                flags.append("high_pos")
            if not res.get("tradable", True):
                flags.append("not_tradable")
            hits.append(Candidate(
                code=canonical(sym),
                name=str(row.get("name", "")),
                screen_score=res["score"],
                reason=(f"周线末端{label}：异动主升 {res['max_runup']:.0%}，收盘极差 {res['close_range']:.1%}，"
                        f"末端/前段量比 {res['vol_shrink']:.2f}（缩量平台）"),
                risk_level="high" if res.get("high_risk") else "",
                risk_flags=flags,
                price=row.get("price"),
                change_pct=row.get("change_pct"),
                amount=row.get("amount"),
                factor_scores={
                    "form": res["form"],
                    "close_range": res["close_range"],
                    "vol_shrink": res["vol_shrink"],
                    "max_runup": res["max_runup"],
                    "long_pos_in_range": res["long_pos_in_range"],
                    "near_trough": res["near_trough"],
                },
                raw=res,
            ))

        hits.sort(key=lambda c: c.screen_score, reverse=True)
        for i, c in enumerate(hits[:max_results], start=1):
            c.rank = i
        return hits[:max_results]


register(TerminalReversalStrategy())

__all__ = ["TerminalReversalStrategy"]
