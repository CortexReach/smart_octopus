"""Strategy: 强催化选股 (strong-catalyst, event-driven).

Pipeline (adapted from the liuqiyi catalyst workflow):
  akshare news -> classify into structured events (LLM if available, keyword fallback)
  -> deterministic 13-category scoring -> sector/stock safety gates -> ranked candidates.

The LLM news-classification is the only step that benefits from a model; everything else is
deterministic. Without a model, a keyword heuristic provides a thin fallback (recall is lower).
"""
from __future__ import annotations

import re
from typing import Dict, List

from .._symbols import canonical, infer_exchange, is_a_share
from ..catalyst import news as news_mod
from ..catalyst.safety import assess_safety
from ..catalyst.scoring import CatalystEvent, score_event
from ..factors.indicators import add_indicators, limit_rate_for
from ..feed import Feed
from ..schemas import Candidate, StrategyInfo
from .base import Strategy, register

# Keyword -> (event_type, subtype) heuristic for the no-LLM fallback.
_KEYWORDS = [
    ("中标", 3, "major_bid"), ("签订", 3, "base_contract"), ("合同", 3, "base_contract"),
    ("订单", 3, "base_contract"), ("大单", 3, "base_contract"),
    ("业绩预增", 1, "beat"), ("净利润同比增长", 1, "beat"), ("扭亏", 1, "turnaround"),
    ("超预期", 1, "upward_revision"),
    ("涨价", 4, "price_up_8"), ("提价", 4, "price_up_8"), ("出口管制", 4, "export_control"),
    ("限产", 4, "env_limit"),
    ("回购", 10, "buyback"), ("增持", 10, "shareholder_increase"),
    ("重组", 5, "asset_injection"), ("并购", 5, "asset_injection"), ("借壳", 5, "asset_injection"),
    ("获批", 6, "new_drug_nda"), ("突破", 6, "core_tech"),
    ("中标公告", 3, "major_bid"),
]
_RUMOR = ("传闻", "据悉", "市场传", "或将", "拟", "传")


def _published_after_15(dt: str) -> bool:
    m = re.search(r"(\d{1,2}):(\d{2})", str(dt or ""))
    if not m:
        return False
    return int(m.group(1)) >= 15


def _keyword_classify(news_items: List[dict]) -> List[dict]:
    """Thin no-LLM fallback: tag news that carry an explicit 6-digit A-share code.

    Accumulates every keyword hit, groups subtypes by event type, and keeps the event type
    with the most subtype signal so multi-signal news can clear its trigger threshold.
    """
    from collections import defaultdict

    out: List[dict] = []
    for it in news_items:
        blob = f"{it.get('title', '')} {it.get('content', '')}"
        codes = [c for c in re.findall(r"(?<!\d)(\d{6})(?!\d)", blob)
                 if is_a_share(f"{c}.{infer_exchange(c)}")]
        if not codes:
            continue
        by_type: dict = defaultdict(dict)
        for kw, et, st in _KEYWORDS:
            if kw in blob:
                by_type[et][st] = True
        if not by_type:
            continue
        # dominant event type = the one with the most distinct subtypes hit
        et = max(by_type, key=lambda t: len(by_type[t]))
        out.append({
            "code": codes[0], "name": "", "event_type": et, "subtypes": dict(by_type[et]),
            "published_after_15": _published_after_15(it.get("datetime", "")),
            "summary": str(it.get("title", ""))[:80], "source_url": it.get("url", ""),
            "rumor_driven": any(r in blob for r in _RUMOR),
        })
    return out


def _stock_risk(feed: Feed, symbol: str) -> tuple:
    """Return (stock_3d_change, consecutive_limit) from recent daily history; (0.0, False) if unknown."""
    df = feed.daily_history(symbol, count=12)
    if df is None or df.empty or len(df) < 4:
        return 0.0, False
    closes = df["close"].to_numpy(dtype=float)
    chg = float(closes[-1] / closes[-4] - 1.0) if closes[-4] > 0 else 0.0
    ind = add_indicators(df, ma_period=5, limit_rate=limit_rate_for(symbol))
    zt = ind["is_zt"].fillna(False).to_numpy()
    consecutive = bool(len(zt) >= 2 and zt[-1] and zt[-2])
    return chg, consecutive


_DECISION_RISK = {"可买入": "low", "半仓": "medium", "观察打板": "high", "暂不推荐": "high", "放弃": "high"}


class CatalystEventStrategy(Strategy):
    meta = StrategyInfo(
        id="catalyst_event",
        name="强催化选股",
        title="强催化选股（事件驱动）",
        description="扫描强新闻/强事件，按13类事件矩阵评分并经安全板块/个股位置过滤，输出事件驱动候选。",
        category="catalyst",
        tags=["catalyst", "event", "news", "fundamental"],
    )

    @property
    def snapshot_source_hint(self) -> str:
        return "akshare_cls_news"

    def generate(self, feed: Feed, *, market: str = "cn", max_results: int = 20,
                 warnings: List[str] | None = None) -> List[Candidate]:
        warnings = warnings if warnings is not None else []
        items = news_mod.fetch_cls_telegraph(limit=60, errors=feed.errors)
        if not items:
            warnings.append("catalyst_event: 新闻源为空（财联社电报获取失败）")
            return []

        events: List[dict] = []
        context = feed.context
        used_llm = False
        from ..llm.bridge import llm_available
        if llm_available(context):
            try:
                from ..llm.rank import classify_news
                events = classify_news(items, context)
                used_llm = True
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"catalyst_event: LLM 分类失败，降级关键词启发式（{type(exc).__name__}）")
        if not events:
            events = _keyword_classify(items)
            if not used_llm:
                warnings.append("catalyst_event: 无 LLM，使用关键词启发式分类（召回较弱）")

        snap = feed.spot_snapshot()
        rows: Dict[str, dict] = {}
        if snap is not None and not snap.empty:
            rows = {r["code"]: r for r in snap.to_dict("records")}

        seen: Dict[str, Candidate] = {}
        for ev_dict in events:
            try:
                c6 = str(ev_dict.get("code", "")).split(".")[0].zfill(6)
                if not is_a_share(f"{c6}.{infer_exchange(c6)}"):
                    continue
                ev = CatalystEvent(
                    code=c6, name=str(ev_dict.get("name", "")),
                    event_type=int(ev_dict.get("event_type", 0)),
                    subtypes=ev_dict.get("subtypes") or {},
                    published_after_15=bool(ev_dict.get("published_after_15")),
                    source_url=str(ev_dict.get("source_url", "")),
                    summary=str(ev_dict.get("summary", "")),
                    rumor_driven=bool(ev_dict.get("rumor_driven")),
                )
                score_res = score_event(ev)
            except (ValueError, TypeError):
                continue
            if not score_res.triggered:
                continue

            symbol = f"{c6}.{infer_exchange(c6)}"
            stock_3d, consecutive = _stock_risk(feed, symbol)
            safety = assess_safety(
                sector_20d_change=0.0,  # sector index series not available -> treat as safe + warn
                stock_3d_change=stock_3d, consecutive_limit=consecutive,
                rumor_driven=ev.rumor_driven, prob_up=0.0,
            )
            row = rows.get(c6, {})
            name = ev.name or str(row.get("name", ""))
            cand = Candidate(
                code=canonical(symbol), name=name,
                screen_score=round(float(score_res.score) + score_res.pos_factor - 1.0, 3),
                reason=(f"事件类型{ev.event_type}（{score_res.grade} {score_res.score}分）"
                        f"｜安全：{safety.decision}"
                        + (f"｜{ev.summary}" if ev.summary else "")),
                risk_level=_DECISION_RISK.get(safety.decision, "medium"),
                risk_flags=([f"safety:{safety.decision}"]
                            + (["consecutive_limit"] if consecutive else [])
                            + (["rumor"] if ev.rumor_driven else [])),
                price=row.get("price"), change_pct=row.get("change_pct"), amount=row.get("amount"),
                industry="",
                factor_scores={
                    "event_type": ev.event_type, "catalyst_score": score_res.score,
                    "grade": score_res.grade, "pos_factor": score_res.pos_factor,
                    "safety_decision": safety.decision, "max_position": safety.max_position,
                    "stock_3d_change": round(stock_3d, 4), "consecutive_limit": consecutive,
                },
                raw={"event": ev_dict, "score_notes": score_res.notes, "safety_reasons": safety.reasons,
                     "source_url": ev.source_url},
            )
            # de-dup: keep the highest-scoring event per code
            prev = seen.get(c6)
            if prev is None or cand.screen_score > prev.screen_score:
                seen[c6] = cand

        warnings.append("catalyst_event: 板块20日涨幅数据缺失，安全板块过滤按‘安全’处理，请结合大盘人工确认")
        hits = sorted(seen.values(), key=lambda c: c.screen_score, reverse=True)
        for i, c in enumerate(hits[:max_results], start=1):
            c.rank = i
        return hits[:max_results]


register(CatalystEventStrategy())

__all__ = ["CatalystEventStrategy"]
