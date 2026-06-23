"""News/sentiment data layer (akshare structured feeds + source whitelist).

Ported from liuqiyi ``catalyst/news``. All fetches degrade gracefully — a network/proxy
failure returns an empty list, never raises. Blacklist (self-media / forums / short-video)
is filtered out, matching the strong-catalyst source whitelist discipline.
"""
from __future__ import annotations

from typing import List, Optional

from ..feed.degrade import SourceErrors, safe_call

BLACKLIST = ("股吧", "雪球", "抖音", "微信", "贴吧", "论坛", "自媒体", "快手",
             "xueqiu", "douyin", "weixin", "tieba", "guba")


def _ak():
    import akshare as ak
    return ak


def _records(df) -> List[dict]:
    try:
        return df.fillna("").to_dict("records")
    except Exception:  # noqa: BLE001
        return []


def fetch_cls_telegraph(limit: int = 50, errors: Optional[SourceErrors] = None) -> List[dict]:
    """财联社电报快讯 (stock_info_global_cls). -> [{title, content, datetime, source}]."""
    df = safe_call(lambda: _ak().stock_info_global_cls(symbol="全部"),
                   what="akshare cls_telegraph", errors=errors, retries=2)
    if df is None:
        return []
    out = []
    for r in _records(df)[:limit]:
        out.append({
            "title": r.get("标题", "") or r.get("title", ""),
            "content": r.get("内容", "") or r.get("content", ""),
            "datetime": f"{r.get('发布日期', '')} {r.get('发布时间', '')}".strip(),
            "source": "财联社",
        })
    return out


def fetch_stock_news(code6: str, errors: Optional[SourceErrors] = None) -> List[dict]:
    """个股新闻 (stock_news_em). code6 = 6-digit, no suffix."""
    df = safe_call(lambda: _ak().stock_news_em(symbol=code6),
                   what=f"akshare stock_news {code6}", errors=errors, retries=1)
    if df is None:
        return []
    out = []
    for r in _records(df):
        out.append({
            "title": r.get("新闻标题", ""), "content": r.get("新闻内容", ""),
            "datetime": r.get("发布时间", ""), "url": r.get("新闻链接", ""),
            "source": r.get("文章来源", ""),
        })
    return filter_whitelist(out)


def filter_whitelist(items: List[dict]) -> List[dict]:
    """Drop blacklisted sources (self-media / forums / etc.). Pure, testable."""
    def ok(it: dict) -> bool:
        blob = f"{it.get('source', '')} {it.get('url', '')}".lower()
        return not any(b in blob for b in BLACKLIST)
    return [it for it in items if ok(it)]


__all__ = ["fetch_cls_telegraph", "fetch_stock_news", "filter_whitelist", "BLACKLIST"]
