# -*- coding: utf-8 -*-
"""
===================================
Copilot 工件只读接口
===================================

职责（只读，fail-open）：
1. 读取模拟盘账户（paper_account.json）
2. 读取预测日志并按置信度分桶（journal.jsonl）
3. 列出 / 读取复盘报告（reports/astock/<date>/*.md）

任何文件缺失 / 损坏均返回安全默认值，不抛 500。
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi import APIRouter

from api.v1.errors import api_error
from api.v1.schemas.copilot import (
    CalibrationResponse,
    JournalBucket,
    PaperPortfolioResponse,
    PaperPosition,
    ReportsResponse,
)

router = APIRouter()

ASTOCK_CONFIG_DIR = Path(__file__).resolve().parents[3] / "config" / "astock"
REPORTS_DIR = Path(__file__).resolve().parents[3] / "reports" / "astock"

_DEFAULT_CASH = 1000000.0
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _read_json(path: Path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


@router.get("/portfolio", response_model=PaperPortfolioResponse)
async def get_portfolio() -> PaperPortfolioResponse:
    data = _read_json(ASTOCK_CONFIG_DIR / "paper_account.json")
    if not isinstance(data, dict):
        return PaperPortfolioResponse(
            cash=_DEFAULT_CASH,
            initial_cash=_DEFAULT_CASH,
            positions=[],
            trades=[],
        )

    positions: list[PaperPosition] = []
    raw_positions = data.get("positions") or {}
    if isinstance(raw_positions, dict):
        for code, info in raw_positions.items():
            if not isinstance(info, dict):
                continue
            try:
                last_mark = info.get("last_mark")
                unrealized = info.get("unrealized")
                positions.append(
                    PaperPosition(
                        code=str(code),
                        qty=int(info.get("qty", 0) or 0),
                        avg_cost=float(info.get("avg_cost", 0.0) or 0.0),
                        strategy=info.get("strategy"),
                        last_mark=(
                            float(last_mark) if last_mark is not None else None
                        ),
                        unrealized=(
                            float(unrealized) if unrealized is not None else None
                        ),
                    )
                )
            except (TypeError, ValueError):
                continue

    trades = data.get("trades") or []
    if not isinstance(trades, list):
        trades = []

    try:
        cash = float(data.get("cash", _DEFAULT_CASH))
    except (TypeError, ValueError):
        cash = _DEFAULT_CASH
    try:
        initial_cash = float(data.get("initial_cash", _DEFAULT_CASH))
    except (TypeError, ValueError):
        initial_cash = _DEFAULT_CASH

    total_unrealized = data.get("total_unrealized")
    if total_unrealized is not None:
        try:
            total_unrealized = float(total_unrealized)
        except (TypeError, ValueError):
            total_unrealized = None

    marked_at = data.get("marked_at")
    if marked_at is not None and not isinstance(marked_at, str):
        marked_at = None

    return PaperPortfolioResponse(
        cash=cash,
        initial_cash=initial_cash,
        positions=positions,
        trades=trades,
        total_unrealized=total_unrealized,
        marked_at=marked_at,
    )


def _extract_confidence(entry: dict):
    """从日志条目中提取数值置信度，支持顶层或 payload 内。"""
    for source in (entry.get("payload"), entry):
        if isinstance(source, dict) and "confidence" in source:
            value = source.get("confidence")
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                return float(value)
    return None


@router.get("/journal/calibration", response_model=CalibrationResponse)
async def get_calibration() -> CalibrationResponse:
    path = ASTOCK_CONFIG_DIR / "journal.jsonl"
    if not path.exists():
        return CalibrationResponse(count=0, buckets=[], scored=False)

    # 读取真实回测评分 sidecar（由 `journal.py score` 写出，只读、无网络）。
    # 结构形如 {"<seq>": {"outcome": "hit"|"miss", ...}}；缺失或为空时 scored=False。
    sidecar = _read_json(ASTOCK_CONFIG_DIR / "journal_scores.json")
    scores = sidecar if isinstance(sidecar, dict) else {}

    # (label, low, high)
    bands = [
        ("低(0-0.3)", 0.0, 0.3),
        ("中(0.3-0.6)", 0.3, 0.6),
        ("高(0.6-1.0)", 0.6, 1.01),
    ]
    counts = [0, 0, 0]
    # 每桶已评分数与命中数，用于在 sidecar 存在时补 hits/hit_rate。
    scored_counts = [0, 0, 0]
    hit_counts = [0, 0, 0]
    unlabeled = 0
    unlabeled_scored = 0
    unlabeled_hits = 0
    total = 0

    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                total += 1
                conf = _extract_confidence(entry)
                # 关联该条预测的评分结果（按 journal 行的 seq 对齐 sidecar key）。
                score = None
                seq = entry.get("seq")
                if seq is not None:
                    score = scores.get(str(seq))
                outcome = (
                    score.get("outcome") if isinstance(score, dict) else None
                )
                if conf is None:
                    unlabeled += 1
                    if outcome is not None:
                        unlabeled_scored += 1
                        if outcome == "hit":
                            unlabeled_hits += 1
                    continue
                placed = False
                for idx, (_, low, high) in enumerate(bands):
                    if low <= conf < high:
                        counts[idx] += 1
                        if outcome is not None:
                            scored_counts[idx] += 1
                            if outcome == "hit":
                                hit_counts[idx] += 1
                        placed = True
                        break
                if not placed:
                    unlabeled += 1
                    if outcome is not None:
                        unlabeled_scored += 1
                        if outcome == "hit":
                            unlabeled_hits += 1
    except OSError:
        return CalibrationResponse(count=0, buckets=[], scored=False)

    has_scores = bool(scores)

    def _bucket(label, low, high, count, scored_n, hits):
        # sidecar 存在时为每桶补 hits / hit_rate；桶内无已评分则 hit_rate=None。
        if has_scores:
            return JournalBucket(
                label=label,
                low=low,
                high=high,
                count=count,
                hits=hits,
                hit_rate=(hits / scored_n) if scored_n else None,
            )
        return JournalBucket(label=label, low=low, high=high, count=count)

    buckets = [
        _bucket(label, low, high, counts[idx], scored_counts[idx], hit_counts[idx])
        for idx, (label, low, high) in enumerate(bands)
    ]
    if unlabeled:
        buckets.append(
            _bucket(
                "未标注",
                -1.0,
                -1.0,
                unlabeled,
                unlabeled_scored,
                unlabeled_hits,
            )
        )

    return CalibrationResponse(count=total, buckets=buckets, scored=has_scores)


@router.get("/reports", response_model=ReportsResponse)
async def get_reports(date: str | None = None) -> ReportsResponse:
    if date is None:
        if not REPORTS_DIR.is_dir():
            return ReportsResponse(dates=[])
        dates = sorted(
            (
                p.name
                for p in REPORTS_DIR.iterdir()
                if p.is_dir() and _DATE_RE.match(p.name)
            ),
            reverse=True,
        )
        return ReportsResponse(dates=dates)

    if not _DATE_RE.match(date):
        raise api_error(400, "invalid_date", f"非法日期格式：{date}")

    day_dir = REPORTS_DIR / date
    if not day_dir.is_dir():
        return ReportsResponse(date=date, reports=[])

    reports = []
    for p in sorted(day_dir.glob("*.md")):
        try:
            content = p.read_text(encoding="utf-8")
        except OSError:
            continue
        reports.append({"name": p.name, "content": content})

    return ReportsResponse(date=date, reports=reports)
