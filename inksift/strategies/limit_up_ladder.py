"""Strategy: 连板梯队 / 涨停情绪 (limit-up ladder).

Ranks today's limit-up pool by consecutive-board height and sealing strength to surface the
market's leading momentum ladder. Pure akshare zt-pool — no K-lines, fast, no key needed.
Recall only: limit-up leaders are high-emotion, high-risk; the host judges entry.
"""
from __future__ import annotations

from typing import List

import pandas as pd

from .._symbols import infer_exchange
from ..feed import Feed
from ..schemas import Candidate, StrategyInfo
from .base import Strategy, register


def _num(v, default=0.0) -> float:
    try:
        f = float(v)
        return f if f == f else default
    except (TypeError, ValueError):
        return default


class LimitUpLadderStrategy(Strategy):
    meta = StrategyInfo(
        id="limit_up_ladder",
        name="连板梯队",
        title="连板梯队 / 涨停情绪",
        description="按最近交易日涨停池的连板高度与封板强度排序，给出市场最强情绪梯队。",
        category="sentiment",
        tags=["sentiment", "limit_up", "momentum", "ladder"],
    )

    @property
    def snapshot_source_hint(self) -> str:
        return "akshare_zt_pool"

    def generate(self, feed: Feed, *, market: str = "cn", max_results: int = 20,
                 warnings: List[str] | None = None) -> List[Candidate]:
        warnings = warnings if warnings is not None else []
        pool = feed.zt_pool()
        if pool is None or pool.empty:
            warnings.append("limit_up_ladder: 涨停池为空或获取失败")
            return []

        boards = pd.to_numeric(pool.get("连板数"), errors="coerce").fillna(1).astype(int) if "连板数" in pool else None
        max_streak = int(boards.max()) if boards is not None and len(boards) else 1

        hits: List[Candidate] = []
        for _, r in pool.iterrows():
            d = r.to_dict()
            code = str(d.get("代码", "")).zfill(6)
            if not code or code == "000000":
                continue
            streak = int(_num(d.get("连板数"), 1))
            amount = _num(d.get("成交额"))
            turnover = _num(d.get("换手率"))
            seal_fund = _num(d.get("封板资金"))
            broken = _num(d.get("炸板次数"))
            industry = str(d.get("所属行业", ""))
            # Score: ladder height dominates; sealing strength & low break-count refine.
            score = streak * 1.0 + min(seal_fund / 1.0e9, 1.0) * 0.5 - broken * 0.15
            flags = []
            if broken >= 1:
                flags.append(f"炸板{int(broken)}次")
            hits.append(Candidate(
                code=f"{code}.{infer_exchange(code)}",
                name=str(d.get("名称", "")),
                screen_score=round(score, 3),
                reason=(f"{streak}连板"
                        + (f"（最高梯队 {max_streak}板）" if streak == max_streak and max_streak > 1 else "")
                        + (f"，{industry}" if industry else "")
                        + (f"，换手 {turnover:.1f}%" if turnover else "")),
                risk_level="high",
                risk_flags=flags,
                price=_num(d.get("最新价")) or None,
                change_pct=_num(d.get("涨跌幅")) or None,
                amount=amount or None,
                industry=industry,
                factor_scores={
                    "consecutive_boards": streak,
                    "seal_fund": seal_fund,
                    "broken_times": broken,
                    "turnover": turnover,
                },
                raw={"as_of": d.get("_as_of")},
            ))

        hits.sort(key=lambda c: (c.factor_scores.get("consecutive_boards", 0), c.screen_score), reverse=True)
        for i, c in enumerate(hits[:max_results], start=1):
            c.rank = i
        return hits[:max_results]


register(LimitUpLadderStrategy())

__all__ = ["LimitUpLadderStrategy"]
