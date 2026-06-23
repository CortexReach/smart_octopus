"""Safety gates (deterministic). Ported from liuqiyi ``catalyst/sector_safety``.

- sector 20-day gain > 20%  -> abandon (exception: strong driver + >=80% historical win -> half)
- stock 3-day gain > 15% or consecutive limit-ups -> watch/board only, not normal buy
- rumor-driven or 3-day gain > 15% -> "暂不推荐"
- otherwise -> buyable

decision in {可买入, 半仓, 观察打板, 暂不推荐, 放弃}; max_position in {0, 0.5, 1.0}.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class SafetyResult:
    sector_ok: bool
    stock_ok: bool
    decision: str
    max_position: float
    reasons: list = field(default_factory=list)


def assess_safety(sector_20d_change: float, stock_3d_change: float, *,
                  consecutive_limit: bool = False, rumor_driven: bool = False,
                  prob_up: float = 0.0) -> SafetyResult:
    reasons: list[str] = []
    sector_ok = sector_20d_change <= 0.20
    stock_ok = (stock_3d_change <= 0.15) and not consecutive_limit

    if rumor_driven:
        reasons.append("传闻驱动 → 暂不推荐")
        return SafetyResult(sector_ok, stock_ok, "暂不推荐", 0.0, reasons)
    if stock_3d_change > 0.15:
        reasons.append(f"个股近3日涨幅 {stock_3d_change:.0%}>15% → 暂不推荐（已透支）")
        return SafetyResult(sector_ok, stock_ok, "暂不推荐", 0.0, reasons)

    if not sector_ok:
        reasons.append(f"板块近20日涨幅 {sector_20d_change:.0%}>20%")
        if consecutive_limit:
            # Already extended on consecutive limits — even a strong driver can't earn a normal
            # half position in an overheated sector; restrict to watch/board only.
            reasons.append("连续涨停 → 观察/打板专用，不进普通池")
            return SafetyResult(sector_ok, stock_ok, "观察打板", 0.0, reasons)
        if prob_up >= 0.80:
            reasons.append("但强驱动+历史上涨概率≥80% → 例外半仓以下")
            return SafetyResult(sector_ok, stock_ok, "半仓", 0.5, reasons)
        return SafetyResult(sector_ok, stock_ok, "放弃", 0.0, reasons)

    if consecutive_limit:
        reasons.append("连续涨停 → 观察/打板专用，不进普通池")
        return SafetyResult(sector_ok, stock_ok, "观察打板", 0.0, reasons)

    reasons.append("板块≤20% 且个股未过度大涨 → 可买入")
    return SafetyResult(sector_ok, True, "可买入", 1.0, reasons)


__all__ = ["SafetyResult", "assess_safety"]
