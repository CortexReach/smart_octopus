"""13-category event-scoring matrix (deterministic).

Ported from liuqiyi ``catalyst/scoring``. Upstream (LLM) decides the event type, which
subtypes fire, and any strength value; this module only aggregates structured attributes
into score / triggered / grade / position-factor. Pure & testable.

Timeliness bonus: +1 for first appearance after 15:00 (+2 for types 11/12/13).
Grade: 全优 = full score for the type; 普通 = triggered but below full; 未触发 = below threshold.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class CatalystEvent:
    code: str = ""
    name: str = ""
    event_type: int = 0                       # 1-13
    subtypes: dict = field(default_factory=dict)   # subtype key -> True or strength value
    published_after_15: bool = False
    source_url: str = ""
    summary: str = ""
    rumor_driven: bool = False


@dataclass
class ScoreResult:
    event_type: int
    score: int
    threshold: int
    triggered: bool
    grade: str
    pos_factor: float
    notes: list = field(default_factory=list)


_RULES: dict[int, dict] = {
    1: {"threshold": 3, "full": 8, "subtypes": {
        "beat": 3, "small_cap": 1, "upward_revision": 2, "turnaround": 2, "analyst_up": 1}, "cap": 8},
    2: {"threshold": 3, "full": 5, "subtypes": {
        "top_doc": 2, "quant_amount": 1, "provincial": 1}, "cap": 5},
    3: {"threshold": 3, "full": 5, "subtypes": {
        "base_contract": 2, "super_order": 2, "major_bid": 1, "high_quality": 1}, "cap": 5},
    4: {"threshold": 3, "full": 5, "subtypes": {
        "export_control": 2, "price_up_8": 2, "env_limit": 1}},
    5: {"threshold": 3, "full": 3, "subtypes": {
        "asset_injection": 2, "control_change": 1}},
    6: {"threshold": 3, "full": 4, "subtypes": {
        "new_drug_nda": 2, "core_tech": 2, "capacity_double": 1}, "cap": 4},
    7: {"threshold": 4, "full": 5, "subtypes": {
        "inst_net_buy": 3, "inst_majority_over30": 1, "inst_3plus": 1,
        "famous_hotmoney_first": 2, "combined_3plus": 1, "first_board_pullback": 2}, "cap": 5},
    8: {"threshold": 4, "full": 6, "subtypes": {
        "us_mapping": 2, "commodity_surge": 2, "hk_mapping": 1}},
    9: {"threshold": 3, "full": 5, "subtypes": {
        "high_dividend": 2, "index_inclusion": 2, "analyst_upgrade": 2,
        "deep_report": 1, "composite": 1}, "cap": 5},
    10: {"threshold": 3, "full": 3, "subtypes": {
        "buyback": 1, "shareholder_increase": 1, "esop": 1}},
    11: {"threshold": 4, "full": 6, "subtypes": {
        "sensitive_sector": 2, "supply_shock": 2}},
    12: {"threshold": 4, "full": 6, "subtypes": {
        "top_statement": 2, "quant_amount": 2}},
    13: {"threshold": 4, "full": 7, "subtypes": {
        "major_event": 2, "direct_catalyst": 2, "market_linkage": 1}},
}


def _timeliness_bonus(event_type: int) -> int:
    return 2 if event_type in (11, 12, 13) else 1


def score_event(ev: CatalystEvent) -> ScoreResult:
    rule = _RULES.get(ev.event_type)
    if rule is None:
        raise ValueError(f"未知事件类型：{ev.event_type}（应为 1-13）")

    score = 0
    pos_factor = 1.0
    notes: list[str] = []
    pts = rule["subtypes"]

    for key, val in ev.subtypes.items():
        if not val:
            continue
        base = pts.get(key)
        if base is None:
            notes.append(f"未知子类已忽略：{key}")
            continue
        score += base
        if ev.event_type == 1 and key == "beat" and isinstance(val, (int, float)) and val is not True:
            if val > 0.50:
                score += 2
                pos_factor = max(pos_factor, 1.35)
                notes.append("业绩超预期>50%：+2 仓位1.2~1.5倍")
            elif val >= 0.30:
                score += 1
                notes.append("业绩超预期30%~50%：+1")

    if ev.published_after_15:
        b = _timeliness_bonus(ev.event_type)
        score += b
        notes.append(f"15:00后时效加分 +{b}")

    cap = rule.get("cap")
    if cap is not None and score > cap:
        notes.append(f"触及总分上限 {cap}（原{score}）")
        score = cap

    threshold = rule["threshold"]
    triggered = score >= threshold
    if not triggered:
        grade = "未触发"
    elif score >= rule["full"]:
        grade = "全优"
    else:
        grade = "普通"

    return ScoreResult(event_type=ev.event_type, score=score, threshold=threshold,
                       triggered=triggered, grade=grade, pos_factor=pos_factor, notes=notes)


__all__ = ["CatalystEvent", "ScoreResult", "score_event"]
