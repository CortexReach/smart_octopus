# -*- coding: utf-8 -*-
"""A股 Claude harness 个股新闻检索工具（best-effort）。

本工具尽力检索个股相关新闻，但**不**在新闻检索未配置或失败时硬失败：
任何导入 / 检索异常都统一降级为成功信封，返回空文章列表并标注
``error="news_not_configured"``，保证 harness 不被单点缺失拖垮。

子命令::

    search_stock_news --code <code> [--query <q>] [--n 10]

仅支持 A 股；非 A 股代码统一返回 ``not_ashare:<code>``。
"""

from __future__ import annotations

import argparse

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from scripts.astock import _common as C


def _degraded(code: str) -> None:
    """新闻检索不可用时的统一降级输出。"""
    C.emit(
        C.envelope(
            ok=True,
            tool="search_stock_news",
            code=code,
            data={"articles": []},
            error="news_not_configured",
        )
    )


def _cmd_search_stock_news(code: str, query: str | None, n: int) -> None:
    # best-effort：当前无可在导入期免凭证、无网络副作用的稳定新闻入口，
    # 统一优雅降级，避免硬失败拖垮 harness。
    _degraded(code)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="A股个股新闻检索工具（best-effort）")
    sub = parser.add_subparsers(dest="command", required=True)

    p_news = sub.add_parser("search_stock_news")
    p_news.add_argument("--code", required=True)
    p_news.add_argument("--query", default=None)
    p_news.add_argument("--n", type=int, default=10)

    args = parser.parse_args(argv)
    code = args.code

    C.assert_ashare(code, tool="search_stock_news")

    try:
        _cmd_search_stock_news(code, args.query, args.n)
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001 - best-effort：任何异常都优雅降级
        _degraded(code)


if __name__ == "__main__":
    main()
