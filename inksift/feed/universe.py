"""Universe selection — reduce the whole market to a manageable candidate set before
fetching K-lines, so a live screen stays fast.
"""
from __future__ import annotations

from typing import List, Optional

from .._symbols import is_a_share, is_st_name
from . import Feed


def select_universe(feed: Feed, *, max_symbols: int = 140, exclude_st: bool = True,
                    min_amount: float = 1.0e8, codes: Optional[List[str]] = None) -> tuple[List[str], int, str]:
    """Pick liquid A-share equities for K-line scanning.

    Returns ``(symbols, snapshot_count, snapshot_source)``. If ``codes`` is given, restrict
    to those (still ordered by liquidity when snapshot data is available).
    """
    snap = feed.spot_snapshot()
    if snap is None or snap.empty:
        # No snapshot — fall back to the caller-provided codes (e.g. from zt pool / news).
        return (list(codes or [])[:max_symbols], 0, "")

    df = snap.copy()
    if exclude_st and "name" in df.columns:
        df = df[~df["name"].map(is_st_name)]
    df = df[df["symbol"].map(is_a_share)]
    if codes:
        wanted = {c.split(".")[0].zfill(6) for c in codes}
        df = df[df["code"].isin(wanted)]
    if "amount" in df.columns:
        df = df[df["amount"].fillna(0) >= min_amount]
        df = df.sort_values("amount", ascending=False)
    symbols = df["symbol"].head(max_symbols).tolist()
    return symbols, int(len(snap)), "akshare_em"


__all__ = ["select_universe"]
