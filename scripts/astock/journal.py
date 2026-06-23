# -*- coding: utf-8 -*-
"""A股 Claude harness 不可变前瞻预测日志（journal）。

每一次分析结论（包括低置信度的 ``eliminate`` 判定）都会被以追加方式封存到
append-only 的 sha256 哈希链日志中，并附带东八区时间戳，以便日后用真实行情
对预测进行复盘评分，且无法事后挑拣（cherry-pick）。

日志文件默认 ``config/astock/journal.jsonl``，可用 ``--journal-file`` 覆盖。
每行一个 JSON 对象::

    {"seq": int, "ts": iso8601+08:00, "prev_hash": str,
     "payload": <dict>, "hash": sha256_hexdigest}

其中 ``hash = sha256((prev_hash + "|" + canonical_payload + "|" + ts + "|"
+ str(seq)).encode("utf-8")).hexdigest()``，``canonical_payload =
json.dumps(payload, sort_keys=True, ensure_ascii=False)``，seq 0 的
``prev_hash`` 为 ``"GENESIS"``。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone

import sys as _sys
import pathlib as _pathlib
_sys.path.insert(0, str(_pathlib.Path(__file__).resolve().parents[2]))
from scripts.astock import _common as C

# 默认日志文件路径（相对仓库根目录）。
_DEFAULT_JOURNAL = os.path.join("config", "astock", "journal.jsonl")

# 评分结果 sidecar 文件名（与 journal 同目录），承载真实行情回测结果。
# journal.jsonl 本身是 append-only 哈希链，绝不在评分时改写。
_SCORES_BASENAME = "journal_scores.json"

# 默认评分窗口（交易日根数），未指定 --horizon 时使用。
_DEFAULT_HORIZON = 5

# 置信度三档桶：[low, high)，最后一档上界 1.01 以纳入 1.0。
_BUCKETS = (
    ("低(0-0.3)", 0.0, 0.3),
    ("中(0.3-0.6)", 0.3, 0.6),
    ("高(0.6-1.0)", 0.6, 1.01),
)

# 东八区时区。
_TZ_CN = timezone(timedelta(hours=8))

# seq 0 的链起点占位前哈希。
_GENESIS = "GENESIS"


def _now() -> str:
    """返回东八区 ISO8601 时间戳。"""
    return datetime.now(_TZ_CN).isoformat()


def _canonical_payload(payload: dict) -> str:
    """规范化 payload，用于稳定哈希。"""
    return json.dumps(payload, sort_keys=True, ensure_ascii=False)


def _compute_hash(prev_hash: str, payload: dict, ts: str, seq: int) -> str:
    """按链契约计算条目哈希。"""
    raw = f"{prev_hash}|{_canonical_payload(payload)}|{ts}|{seq}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _read_entries(path: str) -> list[dict]:
    """读取日志全部条目；文件不存在或为空时返回空列表。"""
    if not os.path.exists(path):
        return []
    entries: list[dict] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            entries.append(json.loads(line))
    return entries


def _cmd_record(args) -> None:
    try:
        payload = json.loads(args.payload)
    except (ValueError, TypeError):
        C.fail("journal_record", None, "bad_payload")
        return

    entries = _read_entries(args.journal_file)
    if entries:
        last = entries[-1]
        seq = int(last["seq"]) + 1
        prev_hash = last["hash"]
    else:
        seq = 0
        prev_hash = _GENESIS

    ts = _now()
    entry_hash = _compute_hash(prev_hash, payload, ts, seq)
    entry = {
        "seq": seq,
        "ts": ts,
        "prev_hash": prev_hash,
        "payload": payload,
        "hash": entry_hash,
    }

    parent = os.path.dirname(args.journal_file)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(args.journal_file, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    C.ok("journal_record", None, {"seq": seq, "hash": entry_hash})


def _cmd_list(args) -> None:
    entries = _read_entries(args.journal_file)
    if args.n is not None and args.n >= 0:
        entries = entries[-args.n:] if args.n else []
    C.ok("journal_list", None, {"entries": entries})


def _cmd_verify(args) -> None:
    entries = _read_entries(args.journal_file)
    prev_hash = _GENESIS
    for entry in entries:
        seq = entry.get("seq")
        if entry.get("prev_hash") != prev_hash:
            C.fail("journal_verify", None, f"chain_broken_at:{seq}")
            return
        recomputed = _compute_hash(
            entry.get("prev_hash", ""),
            entry.get("payload", {}),
            entry.get("ts", ""),
            seq,
        )
        if recomputed != entry.get("hash"):
            C.fail("journal_verify", None, f"chain_broken_at:{seq}")
            return
        prev_hash = entry["hash"]

    head_hash = entries[-1]["hash"] if entries else ""
    C.ok("journal_verify", None, {"count": len(entries), "head_hash": head_hash})


def _scores_path(journal_file: str) -> str:
    """根据 journal 文件路径推导 sidecar 评分文件路径（同目录）。"""
    directory = os.path.dirname(journal_file) or "."
    return os.path.join(directory, _SCORES_BASENAME)


def _save_scores(path: str, scores: dict) -> None:
    """原子写入 sidecar 评分文件（同目录临时文件 + ``os.replace``）。"""
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    tmp = os.path.join(directory, f".{os.path.basename(path)}.tmp.{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(scores, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _as_float(value):
    """尽力把任意值解析为 float；失败返回 None。"""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _is_prediction(payload: dict) -> bool:
    """判断一个 payload 是否是可评分的方向性预测条目。

    需含 ``code``、含数值 ``entry``，且（含数值 ``target`` 或 ``view`` 文本含多/空）；
    ``{"type":"plan",...}`` 等非预测条目会被排除。
    """
    if not isinstance(payload, dict):
        return False
    if not payload.get("code"):
        return False
    if _as_float(payload.get("entry")) is None:
        return False
    if _as_float(payload.get("target")) is not None:
        return True
    view = payload.get("view")
    if isinstance(view, str) and ("多" in view or "空" in view):
        return True
    return False


def _score_prediction(payload: dict, bars: list[dict]) -> str | None:
    """对单条预测做真实行情回测，返回 ``"hit"`` / ``"miss"`` / ``None``。

    ``bars`` 为预测日**之后**、按时间升序的若干根日线，每根含数值 ``high`` /
    ``low`` / ``close``。规则：

    - entry = float(payload["entry"])；target / stop 为 float 或 None。
    - 方向：view 文本含「多」判多头、含「空」判空头；view 不明确时按
      (target>entry → 多头, target<entry → 空头) 推断；都没有则按多头。
    - 顺序遍历 bars，先触发者优先：
        多头 high>=target → hit；low<=stop → miss。
        空头 low<=target → hit；high>=stop → miss。
    - 遍历结束都未触发：用最后一根 close 对比 entry：
        多头 close>entry → hit，否则 miss；空头 close<entry → hit，否则 miss。
    - bars 为空返回 None（未到期 / 数据不足，由调用方计入 pending）。

    近似说明：同一根 K 线内 target 与 stop 同时被触及时，按 target 优先（乐观），
    因为日线粒度无法还原盘中先后顺序。
    """
    if not bars:
        return None

    entry = _as_float(payload.get("entry"))
    if entry is None:
        return None
    target = _as_float(payload.get("target"))
    stop = _as_float(payload.get("stop"))

    view = payload.get("view")
    view_text = view if isinstance(view, str) else ""
    if "多" in view_text:
        is_long = True
    elif "空" in view_text:
        is_long = False
    elif target is not None and target > entry:
        is_long = True
    elif target is not None and target < entry:
        is_long = False
    else:
        is_long = True

    for bar in bars:
        high = _as_float(bar.get("high"))
        low = _as_float(bar.get("low"))
        if is_long:
            # target 优先（乐观近似），再判 stop。
            if target is not None and high is not None and high >= target:
                return "hit"
            if stop is not None and low is not None and low <= stop:
                return "miss"
        else:
            if target is not None and low is not None and low <= target:
                return "hit"
            if stop is not None and high is not None and high >= stop:
                return "miss"

    last_close = _as_float(bars[-1].get("close"))
    if last_close is None:
        return None
    if is_long:
        return "hit" if last_close > entry else "miss"
    return "hit" if last_close < entry else "miss"


def _parse_pred_date(ts):
    """从条目 ts（ISO8601）解析出预测日期（``date``）；失败返回 None。"""
    if not isinstance(ts, str) or not ts:
        return None
    try:
        return datetime.fromisoformat(ts).date()
    except ValueError:
        return None


def _fetch_forward_bars(mgr, code: str, after_date, horizon: int) -> list[dict]:
    """取预测日之后、按时间升序的前 ``horizon`` 根日线（high/low/close）。

    解耦为独立小函数，便于离线测试 monkeypatch 注入合成 bars 而不触网。
    取价或解析异常时返回空列表，让调用方按未到期 / 数据不足处理。
    """
    days = max(horizon * 3, 30) + 10
    df, _source = mgr.get_daily_data(code, days=days)
    if df is None or getattr(df, "empty", True):
        return []
    bars: list[dict] = []
    for _idx, row in df.iterrows():
        row_date = row.get("date")
        if hasattr(row_date, "date"):
            row_date = row_date.date()
        if row_date is None or row_date <= after_date:
            continue
        bars.append(
            {
                "high": _as_float(row.get("high")),
                "low": _as_float(row.get("low")),
                "close": _as_float(row.get("close")),
            }
        )
    return bars[:horizon]


def _bucket_label_for(conf):
    """返回置信度所属桶 label；未标注或越界返回 None。"""
    if conf is None:
        return None
    for label, low, high in _BUCKETS:
        if low <= conf < high:
            return label
    return None


def _cmd_score(args) -> None:
    entries = _read_entries(args.journal_file)
    horizon = args.horizon if args.horizon is not None else _DEFAULT_HORIZON

    scores: dict = {}
    scored = 0
    pending = 0
    errors = 0

    mgr = None  # 懒加载，避免顶层网络依赖；仅在确有预测条目时构造。

    # 桶统计：label -> {count, hits}；外加未标注桶。
    bucket_stats = {label: {"count": 0, "hits": 0} for label, _, _ in _BUCKETS}
    unlabeled_stats = {"count": 0, "hits": 0}

    for entry in entries:
        payload = entry.get("payload")
        if not _is_prediction(payload):
            continue

        seq = entry.get("seq")
        pred_date = _parse_pred_date(entry.get("ts"))
        if pred_date is None:
            pending += 1
            errors += 1
            continue

        if mgr is None:
            try:
                from data_provider.base import (  # 懒加载，避免顶层网络依赖。
                    DataFetcherManager,
                )

                mgr = DataFetcherManager()
            except Exception:  # noqa: BLE001 - 取价层不可用：整体计入 pending。
                pending += 1
                errors += 1
                continue

        try:
            bars = _fetch_forward_bars(mgr, payload["code"], pred_date, horizon)
        except Exception:  # noqa: BLE001 - 单条取价失败降级跳过，不拖垮整体。
            pending += 1
            errors += 1
            continue

        # 可用 bars 不足窗口长度：未到期 / 数据不足，计入 pending，不写 sidecar。
        if len(bars) < horizon:
            pending += 1
            continue

        try:
            outcome = _score_prediction(payload, bars)
        except Exception:  # noqa: BLE001 - 评分异常单条降级。
            pending += 1
            errors += 1
            continue

        if outcome is None:
            pending += 1
            continue

        conf = _as_float(payload.get("confidence"))
        scores[str(seq)] = {
            "outcome": outcome,
            "confidence": conf,
            "horizon": horizon,
            "scored_at": _now(),
        }
        scored += 1

        label = _bucket_label_for(conf)
        stats = bucket_stats[label] if label is not None else unlabeled_stats
        stats["count"] += 1
        if outcome == "hit":
            stats["hits"] += 1

    sidecar = _scores_path(args.journal_file)
    if scores:
        _save_scores(sidecar, scores)

    def _bucket_view(label, stats):
        cnt = stats["count"]
        hits = stats["hits"]
        return {
            "label": label,
            "count": cnt,
            "hits": hits,
            "hit_rate": (hits / cnt) if cnt else None,
        }

    buckets = [_bucket_view(label, bucket_stats[label]) for label, _, _ in _BUCKETS]
    if unlabeled_stats["count"]:
        buckets.append(_bucket_view("未标注", unlabeled_stats))

    C.ok(
        "journal_score",
        None,
        {
            "scored": scored,
            "pending": pending,
            "errors": errors,
            "horizon": horizon,
            "buckets": buckets,
            "sidecar": sidecar if scores else None,
        },
    )


def main(argv=None) -> None:
    # 全局 --journal-file 同时挂在主 parser 与各子命令上，
    # 以便放在子命令前后均可被 argparse 解析。
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--journal-file", default=_DEFAULT_JOURNAL)

    parser = argparse.ArgumentParser(
        description="A股 Claude harness 预测日志", parents=[common]
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_record = sub.add_parser("record", parents=[common])
    p_record.add_argument("--payload", required=True)
    p_record.set_defaults(func=_cmd_record)

    p_list = sub.add_parser("list", parents=[common])
    p_list.add_argument("--n", type=int, default=50)
    p_list.set_defaults(func=_cmd_list)

    p_verify = sub.add_parser("verify", parents=[common])
    p_verify.set_defaults(func=_cmd_verify)

    p_score = sub.add_parser("score", parents=[common])
    p_score.add_argument("--horizon", type=int, default=None)
    p_score.set_defaults(func=_cmd_score)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
