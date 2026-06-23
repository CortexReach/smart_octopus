# -*- coding: utf-8 -*-
"""A股交易日门控 CLI。

用于定时任务（cron / launchd）在触发盘前/盘中/盘后节律前判断「今天是否 A 股
交易日」。交易日进程退出码为 0，非交易日退出码为 1，便于 shell 用 ``&&`` 门控::

    python scripts/astock/trading_day.py && claude -p "..."

输出仍遵循统一 JSON 信封；``data.trading_day`` 为布尔值。判定复用现有
``src.core.trading_calendar.is_market_open``（未安装 exchange-calendars 时
该函数 fail-open 返回 True，即默认按交易日处理）。
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

_TZ_CN = timezone(timedelta(hours=8))

import sys as _sys
import pathlib as _pathlib

_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from src.core.trading_calendar import is_market_open

from scripts.astock import _common as C


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="A股交易日门控")
    parser.add_argument("--date", help="指定日期 YYYY-MM-DD（默认今天）")
    args = parser.parse_args(argv)

    if args.date:
        try:
            check_date = datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            C.fail("trading_day", None, f"invalid_date:{args.date}")
            return
    else:
        # 用东八区当天，与 harness 其余时间戳（_common/paper/journal 均用 _TZ_CN）
        # 口径一致；避免 UTC 主机在北京时间 00:00-08:00 取到落后一天的日期，
        # 导致 cron 在「周一早盘前」等场景误判交易日。
        check_date = datetime.now(_TZ_CN).date()

    try:
        is_trading = bool(is_market_open("cn", check_date))
    except Exception as exc:  # noqa: BLE001 - 门控不应因异常崩溃
        C.fail("trading_day", None, str(exc))
        return

    env = C.envelope(
        ok=True,
        tool="trading_day",
        data={"trading_day": is_trading, "market": "cn", "date": check_date.isoformat()},
    )
    # 退出码语义：交易日 0，非交易日 1（供 cron `&&` 门控）；信封 ok 恒为 True。
    print(C.json.dumps(env, ensure_ascii=False, default=C._json_default))
    _sys.exit(0 if is_trading else 1)


if __name__ == "__main__":
    main()
