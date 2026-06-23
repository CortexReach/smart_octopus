# -*- coding: utf-8 -*-
"""A股 Claude harness 大盘数据工具。

提供大盘指数、市场广度、行业/概念涨跌排名、涨停板池等大盘维度数据，
统一输出 JSON 信封。本工具不涉及单只股票代码，因此无需 A 股代码校验。

子命令::

    indices              主要指数
    breadth              市场广度（涨跌家数等）
    sectors  [--n N]     行业涨跌排名（leaders / laggards）
    concepts [--n N]     概念涨跌排名（leaders / laggards）
    limit_up [--n N] [--date YYYYMMDD]  涨停板池

市场广度等数据可能因数据源权限缺失而不可用，此时返回
``ok=true, data=null, error="unavailable"``，不硬失败拖垮整条分析流程。
"""

from __future__ import annotations

import argparse

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from data_provider.base import DataFetcherManager

from scripts.astock import _common as C


def _unavailable(tool: str) -> None:
    """输出“数据不可用”信封：成功语义但 data 为空。"""
    C.emit(C.envelope(ok=True, tool=tool, data=None, error="unavailable"))


def _cmd_indices(mgr) -> None:
    data = mgr.get_main_indices("cn")
    if not data:
        _unavailable("indices")
        return
    C.ok("indices", None, data)


def _cmd_breadth(mgr) -> None:
    stats = mgr.get_market_stats()
    # 数据层在「所有源均失败」时返回空容器（{}）而非 None；交易日大盘广度
    # 几乎不可能真空，故空即视为不可用，避免把「全失败」伪装成「市场空」。
    if not stats:
        _unavailable("breadth")
        return
    C.ok("breadth", None, stats)


def _cmd_sectors(mgr, n: int) -> None:
    result = mgr.get_sector_rankings(n)
    if not result or (not result[0] and not result[1]):
        _unavailable("sectors")
        return
    C.ok("sectors", None, {"leaders": result[0], "laggards": result[1]})


def _cmd_concepts(mgr, n: int) -> None:
    result = mgr.get_concept_rankings(n)
    if not result or (not result[0] and not result[1]):
        _unavailable("concepts")
        return
    C.ok("concepts", None, {"leaders": result[0], "laggards": result[1]})


def _cmd_limit_up(mgr, n: int, date: str | None) -> None:
    C.ok("limit_up", None, mgr.get_limit_up_pool(date, n))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fetch_market", description="A股大盘数据工具")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("indices", help="主要指数")
    sub.add_parser("breadth", help="市场广度")

    p_sectors = sub.add_parser("sectors", help="行业涨跌排名")
    p_sectors.add_argument("--n", type=int, default=5)

    p_concepts = sub.add_parser("concepts", help="概念涨跌排名")
    p_concepts.add_argument("--n", type=int, default=5)

    p_limit = sub.add_parser("limit_up", help="涨停板池")
    p_limit.add_argument("--n", type=int, default=20)
    p_limit.add_argument("--date", default=None)

    return parser


def main(argv: list[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)
    tool = args.command
    try:
        mgr = DataFetcherManager()
        if tool == "indices":
            _cmd_indices(mgr)
        elif tool == "breadth":
            _cmd_breadth(mgr)
        elif tool == "sectors":
            _cmd_sectors(mgr, args.n)
        elif tool == "concepts":
            _cmd_concepts(mgr, args.n)
        elif tool == "limit_up":
            _cmd_limit_up(mgr, args.n, args.date)
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - 统一降级为失败信封
        C.fail(tool, None, str(exc))


if __name__ == "__main__":
    main()
