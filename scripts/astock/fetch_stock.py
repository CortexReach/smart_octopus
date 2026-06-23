# -*- coding: utf-8 -*-
"""A股 Claude harness 单只股票数据工具。

薄封装现有数据层（``DataFetcherManager``），统一输出 JSON 信封。
仅支持 A 股；非 A 股代码统一返回 ``not_ashare:<code>``。

子命令::

    get_daily_history --code <code> [--days 60]
    get_realtime_quote --code <code>
    get_stock_info --code <code>
    analyze_trend --code <code> [--days 60]
"""

from __future__ import annotations

import argparse
import dataclasses
import math
from typing import Any

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from data_provider.base import DataFetcherManager

from scripts.astock import _common as C


def _f(value: Any) -> float | None:
    """安全转 float：NaN/None/不可转 -> None。"""
    if value is None:
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(result):
        return None
    return result


def _cmd_get_daily_history(mgr: DataFetcherManager, code: str, days: int) -> None:
    try:
        df, source = mgr.get_daily_data(code, days=days)
    except Exception as exc:  # noqa: BLE001 - 统一降级为失败信封
        C.fail("get_daily_history", code, str(exc))
        return
    C.ok("get_daily_history", code, {"rows": C.df_records(df)}, source=source)


def _cmd_get_realtime_quote(mgr: DataFetcherManager, code: str) -> None:
    try:
        quote = mgr.get_realtime_quote(code)
    except Exception as exc:  # noqa: BLE001
        C.fail("get_realtime_quote", code, str(exc))
        return
    if quote is None:
        C.emit(
            C.envelope(
                ok=True,
                tool="get_realtime_quote",
                code=code,
                data=None,
                error="no_realtime",
            )
        )
        return
    C.ok("get_realtime_quote", code, dataclasses.asdict(quote))


def _cmd_get_stock_info(mgr: DataFetcherManager, code: str) -> None:
    try:
        chip = mgr.get_chip_distribution(code)
        data = {
            "name": mgr.get_stock_name(code),
            "capital_flow": mgr.get_capital_flow_context(code),
            "chip": dataclasses.asdict(chip) if chip else None,
        }
    except Exception as exc:  # noqa: BLE001
        C.fail("get_stock_info", code, str(exc))
        return
    C.ok("get_stock_info", code, data)


def _cmd_analyze_trend(mgr: DataFetcherManager, code: str, days: int) -> None:
    try:
        df, source = mgr.get_daily_data(code, days=days)

        close = df["close"]
        high = df["high"]
        low = df["low"]

        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        dif = ema12 - ema26
        dea = dif.ewm(span=9, adjust=False).mean()
        macd = 2 * (dif - dea)

        ma5 = _f(df["ma5"].iloc[-1])
        ma10 = _f(df["ma10"].iloc[-1])
        ma20 = _f(df["ma20"].iloc[-1])

        if ma5 is not None and ma10 is not None and ma20 is not None:
            if ma5 > ma10 > ma20:
                alignment = "bull"
            elif ma5 < ma10 < ma20:
                alignment = "bear"
            else:
                alignment = "mixed"
        else:
            alignment = "mixed"

        ret_5d = None
        if len(close) >= 6:
            base = _f(close.iloc[-6])
            last = _f(close.iloc[-1])
            if base not in (None, 0) and last is not None:
                ret_5d = (last - base) / base * 100.0

        ret_10d = None
        if len(close) >= 11:
            base = _f(close.iloc[-11])
            last = _f(close.iloc[-1])
            if base not in (None, 0) and last is not None:
                ret_10d = (last - base) / base * 100.0

        hist = _f(macd.iloc[-1])
        data = {
            "ma_alignment": alignment,
            "ma5": ma5,
            "ma10": ma10,
            "ma20": ma20,
            "ret_5d": ret_5d,
            "ret_10d": ret_10d,
            "last_volume_ratio": _f(df["volume_ratio"].iloc[-1]),
            "macd": {
                "dif": _f(dif.iloc[-1]),
                "dea": _f(dea.iloc[-1]),
                "hist": hist,
                "hist_color": "red" if (hist is not None and hist >= 0) else "green",
            },
            "recent_high": _f(high.max()),
            "recent_low": _f(low.min()),
        }
    except Exception as exc:  # noqa: BLE001
        C.fail("analyze_trend", code, str(exc))
        return
    C.ok("analyze_trend", code, data, source=source)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="A股单只股票数据工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_daily = sub.add_parser("get_daily_history")
    p_daily.add_argument("--code", required=True)
    p_daily.add_argument("--days", type=int, default=60)

    p_quote = sub.add_parser("get_realtime_quote")
    p_quote.add_argument("--code", required=True)

    p_info = sub.add_parser("get_stock_info")
    p_info.add_argument("--code", required=True)

    p_trend = sub.add_parser("analyze_trend")
    p_trend.add_argument("--code", required=True)
    p_trend.add_argument("--days", type=int, default=60)

    args = parser.parse_args(argv)
    code = args.code

    C.assert_ashare(code, tool=args.command)

    mgr = DataFetcherManager()

    if args.command == "get_daily_history":
        _cmd_get_daily_history(mgr, code, args.days)
    elif args.command == "get_realtime_quote":
        _cmd_get_realtime_quote(mgr, code)
    elif args.command == "get_stock_info":
        _cmd_get_stock_info(mgr, code)
    elif args.command == "analyze_trend":
        _cmd_analyze_trend(mgr, code, args.days)


if __name__ == "__main__":
    main()
