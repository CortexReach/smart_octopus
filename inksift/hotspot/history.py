"""Hotspot history (JSONL) + fallback cache (JSON) I/O.

History lets us compute temporal trend/persistence; the fallback cache lets discovery
degrade to the last good snapshot when the live source fails.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def read_history(path: Optional[Any], *, max_records: int = 4000) -> List[Dict[str, Any]]:
    if not path:
        return []
    p = Path(path)
    if not p.exists():
        return []
    out: List[Dict[str, Any]] = []
    try:
        for line in p.read_text(encoding="utf-8").splitlines()[-max_records:]:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                logger.debug("hotspot history: skipped corrupt line in %s", p)
                continue
    except OSError:
        return []
    return out


def append_history(path: Optional[Any], rows: List[Dict[str, Any]]) -> None:
    if not path or not rows:
        return
    p = Path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        stamp = _utc_now().strftime("%Y-%m-%d")
        ts = _utc_now().isoformat(timespec="seconds")
        with p.open("a", encoding="utf-8") as f:
            for r in rows:
                rec = {"date": stamp, "ts": ts, "topic": r.get("topic") or r.get("name"),
                       "heat_score": r.get("heat_score"), "change_pct": r.get("change_pct")}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        return


def load_cache(path: Optional[Any]) -> tuple[Optional[Any], Optional[float]]:
    """Return (payload, age_hours) for the fallback cache, or (None, None)."""
    if not path:
        return None, None
    p = Path(path)
    if not p.exists():
        return None, None
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
        age_hours = (_utc_now().timestamp() - p.stat().st_mtime) / 3600.0
        return payload, round(age_hours, 2)
    except (OSError, json.JSONDecodeError):
        return None, None


def save_cache(path: Optional[Any], payload: Any) -> None:
    if not path:
        return
    p = Path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        return


__all__ = ["read_history", "append_history", "load_cache", "save_cache"]
