# -*- coding: utf-8 -*-
"""A股 Claude harness — push 工具。

复用现有 ``NotificationService`` 将一份 Markdown 报告推送到已配置的通知渠道，
并按统一 JSON 信封契约输出结果。

内容来源二选一：

- ``--file PATH``：读取该文件内容作为推送正文。
- ``--text "..."``：直接使用给定文本作为推送正文。

两者都未提供时返回 ``error="no_content"``。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from scripts.astock import _common as C
from src.notification import NotificationService


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        prog="push",
        description="复用 NotificationService 推送 Markdown 报告。",
    )
    parser.add_argument("--file", dest="file", default=None, help="读取该文件内容作为推送正文")
    parser.add_argument("--text", dest="text", default=None, help="直接使用该文本作为推送正文")
    args = parser.parse_args(argv)

    if args.file:
        content = Path(args.file).read_text(encoding="utf-8")
    elif args.text:
        content = args.text
    else:
        C.fail("push", None, "no_content")
        return

    try:
        sent = NotificationService().send(content)
    except Exception as e:  # noqa: BLE001 - 任何通知异常都降级为失败信封
        C.fail("push", None, str(e))
        return

    C.emit(
        C.envelope(
            ok=True,
            tool="push",
            data={"sent": bool(sent)},
            error=(None if sent else "no_channel"),
        )
    )


if __name__ == "__main__":
    main()
