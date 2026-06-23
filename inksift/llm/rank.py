"""LLM news classification + candidate ranking (discovery-grade enrichment)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import bridge

_CLASSIFY_SYS = (
    "你是A股盘前强催化事件分类器。给定新闻列表，判定每条是否为真实强事件（剔除利空/传闻），"
    "归入1-13类事件，抽取命中子类与6位股票代码（无法确定则省略该条），判断是否15:00后首次出现。"
    "事件类型：1业绩 2政策 3订单合同 4供给收缩 5重组并购 6技术突破 7龙虎榜 8外盘映射 "
    "9短期高胜率 10公司行动 11宏观地缘 12货币财政 13突发题材。"
    "只输出JSON数组，元素形如："
    '{"code":"600000","name":"名称","event_type":3,"subtypes":{"base_contract":true},'
    '"published_after_15":true,"summary":"一句话","source_url":"","rumor_driven":false}。'
    "不编造代码，不输出多余文字。"
)

_RANK_SYS = (
    "你是A股选股研究助理。对给定候选股做发现层排序与画像（非下单建议）。"
    "只输出JSON对象："
    '{"market_view":"一句话大盘观点","selection_logic":"一句话选股逻辑",'
    '"portfolio_risk":"一句话组合风险","candidates":[{"code":"600000",'
    '"llm_score":0-100,"llm_confidence":0-1,"sector":"","theme":"","tags":[],'
    '"thesis":"一句话逻辑","catalysts":[],"risks":[],"watch_items":[],'
    '"invalidators":[],"style_fit":""}]}。实事求是，不夸大，不编造。'
)


def classify_news(news_items: List[Dict[str, Any]], context: Optional[Dict[str, Any]] = None,
                  *, limit: int = 60) -> List[Dict[str, Any]]:
    """Classify raw news into structured catalyst events via the LLM.

    Returns ``[]`` when there is no input or the model yields no usable items. Backend or
    JSON-parse failures propagate as exceptions — the caller (catalyst_event strategy) catches
    them, records a warning, and falls back to the keyword heuristic, so errors stay visible.
    """
    if not news_items:
        return []
    lines = []
    for i, it in enumerate(news_items[:limit]):
        title = str(it.get("title", "")).strip()
        content = str(it.get("content", "")).strip()[:180]
        when = str(it.get("datetime", "")).strip()
        lines.append(f"{i + 1}. [{when}] {title} | {content}")
    user = "新闻列表：\n" + "\n".join(lines)
    text = bridge.complete(
        [{"role": "system", "content": _CLASSIFY_SYS}, {"role": "user", "content": user}],
        context=context, temperature=0.1, max_tokens=2400,
    )
    data = bridge.parse_json(text)
    if not isinstance(data, list):
        return []
    out: List[Dict[str, Any]] = []
    for d in data:
        if isinstance(d, dict) and d.get("code") and d.get("event_type"):
            out.append(d)
    return out


def rank_candidates(result, context: Optional[Dict[str, Any]] = None, *, feed=None) -> None:
    """Annotate ``result.candidates`` with LLM scores/profiles in place. Best-effort."""
    candidates = result.candidates
    if not candidates:
        return
    lines = []
    for c in candidates[:40]:
        fs = ", ".join(f"{k}={v}" for k, v in list(c.factor_scores.items())[:5])
        lines.append(f"{c.code} {c.name} | 机械分 {c.screen_score} | {c.reason} | 因子: {fs}")
    user = "候选股（来自策略 %s）：\n%s" % (result.strategy, "\n".join(lines))

    try:
        text = bridge.complete(
            [{"role": "system", "content": _RANK_SYS}, {"role": "user", "content": user}],
            context=context, temperature=0.3, max_tokens=2600,
        )
        data = bridge.parse_json(text)
    except Exception as exc:  # noqa: BLE001
        result.llm_parse_errors.append(f"rank: {type(exc).__name__}: {str(exc)[:120]}")
        return

    if not isinstance(data, dict):
        result.llm_parse_errors.append("rank: response was not a JSON object")
        return

    result.llm_market_view = str(data.get("market_view", ""))[:300]
    result.llm_selection_logic = str(data.get("selection_logic", ""))[:300]
    result.llm_portfolio_risk = str(data.get("portfolio_risk", ""))[:300]

    by_code = {c.code.split(".")[0]: c for c in candidates}
    matched = 0
    for item in (data.get("candidates") or []):
        if not isinstance(item, dict):
            continue
        code6 = str(item.get("code", "")).split(".")[0].zfill(6)
        cand = by_code.get(code6)
        if cand is None:
            continue
        matched += 1
        llm_score = item.get("llm_score")
        try:
            cand.llm_score = float(llm_score) if llm_score is not None else None
        except (TypeError, ValueError):
            cand.llm_score = None
        try:
            cand.llm_confidence = float(item.get("llm_confidence")) if item.get("llm_confidence") is not None else None
        except (TypeError, ValueError):
            cand.llm_confidence = None
        cand.llm_sector = str(item.get("sector", ""))
        cand.llm_theme = str(item.get("theme", ""))
        cand.llm_tags = [str(t) for t in (item.get("tags") or [])]
        cand.llm_thesis = str(item.get("thesis", ""))
        cand.llm_catalysts = [str(t) for t in (item.get("catalysts") or [])]
        cand.llm_risks = [str(t) for t in (item.get("risks") or [])]
        cand.llm_watch_items = [str(t) for t in (item.get("watch_items") or [])]
        cand.llm_invalidators = [str(t) for t in (item.get("invalidators") or [])]
        cand.llm_style_fit = str(item.get("style_fit", ""))
        if cand.llm_thesis and not cand.ranking_reason:
            cand.ranking_reason = cand.llm_thesis

    # Re-rank by LLM score when available; keep mechanical order as tiebreak.
    if matched:
        candidates.sort(
            key=lambda c: (c.llm_score if c.llm_score is not None else -1, c.screen_score),
            reverse=True,
        )
        for i, c in enumerate(candidates, start=1):
            c.rank = i
            if c.llm_score is not None:
                c.final_score = c.llm_score
        result.llm_ranked = True
        result.llm_coverage = matched


__all__ = ["classify_news", "rank_candidates"]
