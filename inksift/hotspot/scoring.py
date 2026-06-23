"""Hotspot temporal scoring — trend / persistence / stage from history."""
from __future__ import annotations

from typing import Any, Dict, List


def _by_topic(history: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for rec in history:
        topic = rec.get("topic")
        if topic:
            out.setdefault(str(topic), []).append(rec)
    return out


def _stage(change_pct: float, trend_score: float, observations: int) -> str:
    """Lifecycle stage from current strength + momentum + how long it's been hot."""
    if observations <= 1:
        return "初次异动"
    if change_pct >= 3.0 and trend_score > 0:
        return "加速发酵" if observations <= 3 else "快速拉升"
    if trend_score > 0:
        return "持续发酵"
    if change_pct < 0:
        return "退潮"
    return "震荡分歧"


def score_hotspots(rows: List[Dict[str, Any]], history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Annotate today's normalized rows with trend_score / persistence_score / stage / observations.

    rows: normalized dicts with at least {topic, name, heat_score, change_pct, leaders, ...}.
    """
    hist = _by_topic(history)
    out: List[Dict[str, Any]] = []
    for r in rows:
        topic = str(r.get("topic") or r.get("name") or "")
        prev = hist.get(topic, [])
        observations = len(prev) + 1
        prev_heat = None
        for rec in reversed(prev):
            if rec.get("heat_score") is not None:
                prev_heat = float(rec["heat_score"])
                break
        heat = float(r.get("heat_score") or 0.0)
        if prev_heat is None:
            trend_score = 0.0
        else:
            trend_score = round(heat - prev_heat, 3)
        # persistence: consecutive recent days the topic appeared (capped at 1.0)
        persistence_score = round(min(len(prev) / 5.0, 1.0), 3)
        change_pct = float(r.get("change_pct") or 0.0)
        r = dict(r)
        r["trend_score"] = trend_score
        r["persistence_score"] = persistence_score
        r["observations"] = observations
        r["stage"] = _stage(change_pct, trend_score, observations)
        out.append(r)
    return out


__all__ = ["score_hotspots"]
