"""Tickflow REST client -> pandas DataFrame (primary K-line source).

Adapted from the liuqiyi ``tickflow_feed`` module. Columnar Tickflow responses
(``{"data":{"open":[],...}}``) become a standard OHLCV DataFrame with a tz-naive
Asia/Shanghai DatetimeIndex. Volume is in *hands* (1 hand = 100 shares); ratios are
unit-agnostic so we keep hands by default.

The free/default key has no intraday permission (1d and coarser only).
"""
from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)

BASE_URL = "https://api.tickflow.org/v1"

# Tickflow adjust enum  <-  common aliases
ADJUST_ALIAS = {
    "qfq": "forward",
    "hfq": "backward",
    "none": "none",
    "forward": "forward",
    "backward": "backward",
}


def _key_from_dotenv() -> Optional[str]:
    """Zero-dependency fallback: read TICKFLOW_API_KEY from the repo-root .env."""
    # inksift/feed/tickflow.py -> repo root is parents[2]
    root = Path(__file__).resolve().parents[2]
    for candidate in (root / ".env", Path.cwd() / ".env"):
        try:
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith("TICKFLOW_API_KEY") and "=" in line:
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
        except FileNotFoundError:
            continue
        except OSError:
            continue
    return None


class TickflowClient:
    """Thin REST wrapper: shared session + retry/backoff, no SDK required."""

    def __init__(self, api_key: Optional[str] = None, timeout: float = 30.0,
                 max_retries: int = 3, base_url: str = BASE_URL):
        self.api_key = api_key or os.environ.get("TICKFLOW_API_KEY") or _key_from_dotenv()
        if not self.api_key:
            raise ValueError(
                "Missing Tickflow API key: pass api_key=, set TICKFLOW_API_KEY, or add it to .env"
            )
        self.timeout = timeout
        self.max_retries = max_retries
        self.base_url = base_url
        self._s = requests.Session()
        self._s.headers.update({"x-api-key": self.api_key})

    def _get(self, path: str, params: dict) -> dict:
        last: Optional[BaseException] = None
        for i in range(self.max_retries):
            try:
                r = self._s.get(f"{self.base_url}{path}", params=params, timeout=self.timeout)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (429, 500, 502, 503, 504):
                    last = RuntimeError(f"{r.status_code}: {r.text[:200]}")
                    wait = 2 ** i
                    if r.status_code == 429:
                        m = re.search(r"(\d+)\s*ms", r.text)
                        wait = min(int(m.group(1)) / 1000 + 1, 65) if m else max(wait, 20)
                    time.sleep(wait)
                    continue
                raise RuntimeError(f"tickflow {r.status_code}: {r.text[:300]}")
            except requests.RequestException as e:
                last = e
                time.sleep(2 ** i)
        raise RuntimeError(f"tickflow request failed: {last}")

    def klines_raw(self, symbol: str, period: str = "1d", count: int = 100,
                   adjust: str = "forward", start_time: Optional[int] = None,
                   end_time: Optional[int] = None) -> dict:
        params = {"symbol": symbol, "period": period, "count": count,
                  "adjust": ADJUST_ALIAS.get(adjust, adjust)}
        if start_time is not None:
            params["start_time"] = start_time
        if end_time is not None:
            params["end_time"] = end_time
        return self._get("/klines", params)

    def klines_batch_raw(self, symbols: list[str], period: str = "1d", count: int = 100,
                         adjust: str = "forward") -> dict:
        params = {"symbols": ",".join(symbols), "period": period, "count": count,
                  "adjust": ADJUST_ALIAS.get(adjust, adjust)}
        return self._get("/klines/batch", params)

    def instruments(self, exchange: str) -> list[dict]:
        return self._get(f"/exchanges/{exchange}/instruments", {}).get("data", [])

    def quotes(self, symbols: list[str]) -> dict:
        return self._get("/quotes", {"symbols": ",".join(symbols)})


def _columnar_to_df(payload: dict, symbol: str) -> pd.DataFrame:
    data = payload.get("data")
    if not data or not data.get("timestamp"):
        msg = payload.get("message") or payload.get("code") or "empty"
        raise RuntimeError(f"tickflow empty data ({symbol}): {msg}")
    df = pd.DataFrame({
        "open": data["open"],
        "high": data["high"],
        "low": data["low"],
        "close": data["close"],
        "volume": data["volume"],
        "amount": data.get("amount"),
    })
    dt = pd.to_datetime(data["timestamp"], unit="ms", utc=True).tz_convert("Asia/Shanghai").tz_localize(None)
    df.index = pd.DatetimeIndex(dt, name="datetime")
    df["symbol"] = symbol
    df = df.sort_index()
    return df


def get_klines(symbol: str, period: str = "1d", count: int = 100, adjust: str = "forward",
               client: Optional[TickflowClient] = None, **kw) -> pd.DataFrame:
    client = client or TickflowClient()
    payload = client.klines_raw(symbol, period=period, count=count, adjust=adjust, **kw)
    return _columnar_to_df(payload, symbol)


def get_klines_batch(symbols: list[str], period: str = "1d", count: int = 100,
                     adjust: str = "forward", client: Optional[TickflowClient] = None,
                     chunk: int = 50, pause: float = 0.0) -> dict:
    client = client or TickflowClient()
    out: dict = {}
    n = len(symbols)
    for i in range(0, n, chunk):
        part = symbols[i:i + chunk]
        payload = client.klines_batch_raw(part, period=period, count=count, adjust=adjust)
        data = payload.get("data", {})
        for sym, cols in data.items():
            try:
                out[sym] = _columnar_to_df({"data": cols}, sym)
            except RuntimeError as exc:
                logger.debug("tickflow batch: skipped %s (%s)", sym, exc)
        if pause and i + chunk < n:
            time.sleep(pause)
    return out


__all__ = ["TickflowClient", "get_klines", "get_klines_batch", "BASE_URL"]
