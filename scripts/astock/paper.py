# -*- coding: utf-8 -*-
"""A股 Claude harness 本地模拟纸面交易账本（paper trading ledger）。

仅用于建议 + 模拟交易，永不对接真实券商。账本以 JSON 文件持久化，
默认 ``config/astock/paper_account.json``，可通过 ``--account-file`` 覆盖。

统一输出 JSON 信封（见 ``scripts/astock/_common.py``）。
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from scripts.astock import _common as C

_DEFAULT_ACCOUNT_FILE = "config/astock/paper_account.json"
_DEFAULT_INITIAL_CASH = 1_000_000.0
_TZ_CN = timezone(timedelta(hours=8))


def _now() -> str:
    return datetime.now(_TZ_CN).isoformat()


def _fresh_account() -> dict:
    return {
        "cash": _DEFAULT_INITIAL_CASH,
        "positions": {},
        "trades": [],
        "initial_cash": _DEFAULT_INITIAL_CASH,
    }


def _load(path: str) -> dict:
    """读取账本；文件缺失时返回全新账户。"""
    if not os.path.exists(path):
        return _fresh_account()
    with open(path, "r", encoding="utf-8") as f:
        acct = json.load(f)
    # 防御性补齐缺失字段。
    acct.setdefault("cash", _DEFAULT_INITIAL_CASH)
    acct.setdefault("positions", {})
    acct.setdefault("trades", [])
    acct.setdefault("initial_cash", _DEFAULT_INITIAL_CASH)
    return acct


def _save(path: str, acct: dict) -> None:
    """原子写入账本：同目录临时文件 + ``os.replace``。"""
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    tmp = os.path.join(directory, f".{os.path.basename(path)}.tmp.{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(acct, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _parse_price(tool: str, code: str, raw) -> float:
    """解析并校验价格：非数值或 <=0 时走统一失败信封（不写账本）。"""
    try:
        price = float(raw)
    except (TypeError, ValueError):
        C.fail(tool, code, "invalid_price")
    if price <= 0:
        C.fail(tool, code, "invalid_price")
    return price


def _parse_qty(tool: str, code: str, raw) -> int:
    """解析并校验数量：非整数或 <=0 时走统一失败信封（不写账本）。"""
    try:
        qty = int(raw)
    except (TypeError, ValueError):
        C.fail(tool, code, "invalid_qty")
    if qty <= 0:
        C.fail(tool, code, "invalid_qty")
    return qty


def _cmd_buy(args) -> None:
    code = args.code
    C.assert_ashare(code, tool="paper_buy")
    price = _parse_price("paper_buy", code, args.price)
    qty = _parse_qty("paper_buy", code, args.qty)
    acct = _load(args.account_file)
    cost = price * qty
    if cost > acct["cash"]:
        C.fail("paper_buy", code, "insufficient_cash")
    positions = acct["positions"]
    pos = positions.get(code, {"qty": 0, "avg_cost": 0.0, "strategy": None})
    old_qty = pos["qty"]
    old_avg = pos["avg_cost"]
    new_qty = old_qty + qty
    new_avg = (old_qty * old_avg + qty * price) / new_qty
    pos["qty"] = new_qty
    pos["avg_cost"] = new_avg
    if args.strategy is not None:
        pos["strategy"] = args.strategy
    positions[code] = pos
    acct["cash"] -= cost
    acct["trades"].append(
        {
            "ts": _now(),
            "action": "buy",
            "code": code,
            "price": price,
            "qty": qty,
            "amount": cost,
            "reason": args.reason,
            "strategy": args.strategy,
            "realized_pnl": 0.0,
        }
    )
    _save(args.account_file, acct)
    C.ok("paper_buy", code, {"cash": acct["cash"], "position": positions[code]})


def _cmd_sell(args) -> None:
    code = args.code
    C.assert_ashare(code, tool="paper_sell")
    price = _parse_price("paper_sell", code, args.price)
    qty = _parse_qty("paper_sell", code, args.qty)
    acct = _load(args.account_file)
    positions = acct["positions"]
    pos = positions.get(code)
    if pos is None or pos["qty"] < qty:
        C.fail("paper_sell", code, "insufficient_position")
    avg_cost = pos["avg_cost"]
    realized = (price - avg_cost) * qty
    proceeds = price * qty
    # 在可能 del 持仓之前确定策略归因：优先显式传入，缺省回溯持仓策略。
    # 全部平仓后 code 会从 positions 删除，故不能依赖 `code in positions`。
    strat = args.strategy if getattr(args, "strategy", None) else pos.get("strategy")
    acct["cash"] += proceeds
    pos["qty"] -= qty
    if pos["qty"] == 0:
        del positions[code]
    acct["trades"].append(
        {
            "ts": _now(),
            "action": "sell",
            "code": code,
            "price": price,
            "qty": qty,
            "amount": proceeds,
            "reason": args.reason,
            "strategy": strat,
            "realized_pnl": realized,
        }
    )
    _save(args.account_file, acct)
    C.ok("paper_sell", code, {"cash": acct["cash"], "realized_pnl": realized})


def _cmd_positions(args) -> None:
    acct = _load(args.account_file)
    C.ok(
        "positions",
        None,
        {
            "cash": acct["cash"],
            "positions": acct["positions"],
            "initial_cash": acct["initial_cash"],
        },
    )


def _cmd_history(args) -> None:
    acct = _load(args.account_file)
    n = int(args.n)
    C.ok("history", None, {"trades": acct["trades"][-n:]})


def _cmd_mark(args) -> None:
    try:
        from data_provider.base import DataFetcherManager  # 懒加载，避免顶层网络依赖。

        acct = _load(args.account_file)
        mgr = DataFetcherManager()
        marks = []
        total_unrealized = 0.0
        for code, pos in acct["positions"].items():
            quote = mgr.get_realtime_quote(code)
            mark = getattr(quote, "last", None)
            if mark is None:
                mark = getattr(quote, "price", None)
            qty = pos["qty"]
            avg_cost = pos["avg_cost"]
            if mark is None:
                # 本轮取不到报价：显式置空该持仓的标记，避免残留上一轮旧值，
                # 保证「逐仓 unrealized 之和 == total_unrealized」口径一致。
                pos["last_mark"] = None
                pos["unrealized"] = None
                marks.append(
                    {
                        "code": code,
                        "qty": qty,
                        "avg_cost": avg_cost,
                        "mark": None,
                        "unrealized": None,
                        "stale": True,
                    }
                )
                continue
            unrealized = (mark - avg_cost) * qty
            total_unrealized += unrealized
            # 回写到持仓，便于只读消费方（如 Web Copilot）展示现价与浮动盈亏。
            pos["last_mark"] = mark
            pos["unrealized"] = unrealized
            marks.append(
                {
                    "code": code,
                    "qty": qty,
                    "avg_cost": avg_cost,
                    "mark": mark,
                    "unrealized": unrealized,
                }
            )
        # 持久化整体浮动盈亏与标记时间，供只读接口直接读取（接口保持无网络依赖）。
        acct["total_unrealized"] = total_unrealized
        acct["marked_at"] = _now()
        _save(args.account_file, acct)
        C.ok(
            "mark",
            None,
            {
                "cash": acct["cash"],
                "marks": marks,
                "total_unrealized": total_unrealized,
                "marked_at": acct["marked_at"],
            },
        )
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - 统一降级为失败信封。
        C.fail("mark", None, str(exc))


def main(argv=None) -> None:
    # 公共参数父解析器：让 ``--account-file`` 在子命令前后均可使用。
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--account-file", default=_DEFAULT_ACCOUNT_FILE)

    parser = argparse.ArgumentParser(description="A股模拟纸面交易账本", parents=[common])
    sub = parser.add_subparsers(dest="command", required=True)

    p_buy = sub.add_parser("buy", parents=[common])
    p_buy.add_argument("--code", required=True)
    p_buy.add_argument("--price", required=True)
    p_buy.add_argument("--qty", required=True)
    p_buy.add_argument("--reason", default=None)
    p_buy.add_argument("--strategy", default=None)
    p_buy.set_defaults(func=_cmd_buy)

    p_sell = sub.add_parser("sell", parents=[common])
    p_sell.add_argument("--code", required=True)
    p_sell.add_argument("--price", required=True)
    p_sell.add_argument("--qty", required=True)
    p_sell.add_argument("--reason", default=None)
    p_sell.add_argument("--strategy", default=None)
    p_sell.set_defaults(func=_cmd_sell)

    p_pos = sub.add_parser("positions", parents=[common])
    p_pos.set_defaults(func=_cmd_positions)

    p_hist = sub.add_parser("history", parents=[common])
    p_hist.add_argument("--n", default=50)
    p_hist.set_defaults(func=_cmd_history)

    p_mark = sub.add_parser("mark", parents=[common])
    p_mark.set_defaults(func=_cmd_mark)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
