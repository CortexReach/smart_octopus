# -*- coding: utf-8 -*-
"""A股 Claude harness 共享基础模块。

所有 ``scripts/astock/`` 下的 CLI 工具共用本模块，统一输出 JSON 信封，
统一 A 股校验、错误处理与退出码语义。

统一 JSON 信封契约（所有工具的唯一 stdout 协议）::

    {
        "ok": bool,
        "tool": str,
        "code": str | null,
        "data": any,
        "source": str | null,
        "error": str | null,
        "generated_at": iso8601 (+08:00)
    }

成功时 ``ok=true`` 且进程退出码为 0；失败时 ``ok=false``、``data=null``、
``error`` 非空且进程退出码为 1。非 A 股代码统一返回
``error="not_ashare:<code>"``。
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from data_provider.base import normalize_stock_code
from src.config import get_config
from src.core.trading_calendar import get_market_for_stock

# 东八区时区（用于 generated_at 时间戳）。
_TZ_CN = timezone(timedelta(hours=8))


def is_ashare(code: str) -> bool:
    """判断 ``code`` 是否为 A 股代码。

    任何归一化或市场判定异常都视为非 A 股，避免单点异常拖垮调用方。
    """
    try:
        return get_market_for_stock(normalize_stock_code(code)) == "cn"
    except Exception:
        return False


def envelope(
    *,
    ok: bool,
    tool: str,
    code: str | None = None,
    data: Any = None,
    source: str | None = None,
    error: str | None = None,
) -> dict:
    """构造统一 JSON 信封字典。"""
    return {
        "ok": ok,
        "tool": tool,
        "code": code,
        "data": data,
        "source": source,
        "error": error,
        "generated_at": datetime.now(_TZ_CN).isoformat(),
    }


def _json_default(o: Any) -> Any:
    """``json.dumps`` 的兜底序列化器。

    防御性地懒加载 pandas / numpy，缺失时退化为 ``str(o)``。
    """
    # pandas Timestamp / datetime -> isoformat
    if hasattr(o, "isoformat"):
        return o.isoformat()

    # Decimal -> float
    if isinstance(o, Decimal):
        return float(o)

    try:
        import pandas as pd  # noqa: WPS433 - 懒加载

        if isinstance(o, pd.DataFrame):
            return o.to_dict("records")
    except Exception:
        pass

    try:
        import numpy as np  # noqa: WPS433 - 懒加载

        if isinstance(o, np.generic):
            return o.item()
    except Exception:
        pass

    return str(o)


def emit(env: dict) -> None:
    """输出信封 JSON 到 stdout，并按 ``ok`` 决定退出码。"""
    print(json.dumps(env, ensure_ascii=False, default=_json_default))
    sys.exit(0 if env["ok"] else 1)


def df_records(df) -> list:
    """将 DataFrame 转为记录列表，NaN/NaT -> None。

    先转 ``object`` 再 ``where`` 才能让 None 真正落地：在浮点列上直接
    ``where(..., None)`` 会被 pandas 重新强转回 NaN（dtype 保持 float64），
    导致序列化出非法 JSON 的 ``NaN`` 字面量。
    """
    cleaned = df.astype(object).where(df.notna(), None)
    return cleaned.to_dict("records")


def assert_ashare(code: str, *, tool: str) -> None:
    """非 A 股代码时输出失败信封并以退出码 1 终止进程。"""
    if not is_ashare(code):
        emit(envelope(ok=False, tool=tool, code=code, error=f"not_ashare:{code}"))


def fail(tool: str, code: str | None, error: str) -> None:
    """输出失败信封并以退出码 1 终止进程。"""
    emit(envelope(ok=False, tool=tool, code=code, error=error))


def ok(tool: str, code: str | None, data: Any, source: str | None = None) -> None:
    """输出成功信封并以退出码 0 终止进程。"""
    emit(envelope(ok=True, tool=tool, code=code, data=data, source=source))


def load_config():
    """返回项目配置单例。"""
    return get_config()
