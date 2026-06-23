# -*- coding: utf-8 -*-
"""A股 Claude harness 全市场筛选原料工具。

本工具提供**全市场原始筛选原料**（涨停池、行业/概念龙头、热门股），
统一输出 JSON 信封。screen.py **不**按选股策略过滤数据；策略层（选股
策略 YAML 的筛选条件）由 workflow 中的 Claude 在拿到本工具输出后再行
应用。这里只负责把原料拉全、拉干净。

子命令::

    limit_up --n 20 [--date]
    sector_leaders --n 5
    concept_leaders --n 5
    hot --n 10

数据源全部失败（返回空容器）时，统一降级为成功信封 ``data=[]``、
``error="unavailable"``，避免单点缺数据拖垮 harness，也避免把「全失败」
伪装成「市场无数据」。
"""

from __future__ import annotations

import argparse

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from data_provider.akshare_fetcher import AkshareFetcher
from data_provider.base import DataFetcherManager

from scripts.astock import _common as C


def _emit_unavailable(tool: str) -> None:
    """数据源返回 None 时的统一降级输出。"""
    C.emit(C.envelope(ok=True, tool=tool, data=[], error="unavailable"))


def _cmd_limit_up(n: int, date: str | None) -> None:
    data = DataFetcherManager().get_limit_up_pool(date=date, n=n)
    if data is None:
        _emit_unavailable("limit_up")
        return
    C.ok("limit_up", None, data)


def _cmd_sector_leaders(n: int) -> None:
    rankings = DataFetcherManager().get_sector_rankings(n=n)
    # 数据层全源失败时返回 ([], [])，并非 None；领涨榜在交易日不可能真空，
    # 故空领涨即视为不可用，避免静默上报空数据。
    if not rankings or not rankings[0]:
        _emit_unavailable("sector_leaders")
        return
    C.ok("sector_leaders", None, rankings[0])


def _cmd_concept_leaders(n: int) -> None:
    rankings = DataFetcherManager().get_concept_rankings(n=n)
    if not rankings or not rankings[0]:
        _emit_unavailable("concept_leaders")
        return
    C.ok("concept_leaders", None, rankings[0])


def _cmd_hot(n: int) -> None:
    data = AkshareFetcher().get_hot_stocks(n=n)
    if not data:
        _emit_unavailable("hot")
        return
    C.ok("hot", None, data)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="A股全市场筛选原料工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_limit = sub.add_parser("limit_up")
    p_limit.add_argument("--n", type=int, default=20)
    p_limit.add_argument("--date", default=None)

    p_sector = sub.add_parser("sector_leaders")
    p_sector.add_argument("--n", type=int, default=5)

    p_concept = sub.add_parser("concept_leaders")
    p_concept.add_argument("--n", type=int, default=5)

    p_hot = sub.add_parser("hot")
    p_hot.add_argument("--n", type=int, default=10)

    args = parser.parse_args(argv)

    try:
        if args.command == "limit_up":
            _cmd_limit_up(args.n, args.date)
        elif args.command == "sector_leaders":
            _cmd_sector_leaders(args.n)
        elif args.command == "concept_leaders":
            _cmd_concept_leaders(args.n)
        elif args.command == "hot":
            _cmd_hot(args.n)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - 统一降级为失败信封
        C.fail(args.command, None, str(exc))


if __name__ == "__main__":
    main()
