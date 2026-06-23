# -*- coding: utf-8 -*-
"""Web → Claude CLI harness 桥接服务。

把 Web 页面的「分析请求」重接到本机已登录的 ``claude`` CLI（A 股 harness 大脑）：
页面点击 → 校验输入 → 后台以 ``claude -p`` headless 触发对应 ``astock-*`` 技能 →
技能自行调用 ``scripts/astock/*`` 工具并把报告写到 ``reports/astock/<date>/`` →
本服务定位该报告，供前端用 Copilot 既有 reports 接口取 markdown 渲染。

设计要点（与 docs/superpowers/specs/2026-06-22-astock-web-claude-harness-bridge-design.md 一致）：

- **自包含、可独立测试**：不复用 in-app ``task_queue``；作业用线程池后台执行。
- **安全**：一律 ``subprocess.run([claude_bin, "-p", prompt])``（argv，绝不 shell 插值）；
  个股代码先过 A 股白名单校验。
- **绝不静默回退**：claude 不可用时由调用方明确报错，不退回旧 LLM 流水线。

仅供研究学习，不构成投资建议。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import uuid
from fnmatch import fnmatch
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from data_provider.base import normalize_stock_code
from src.core.trading_calendar import get_market_for_stock

_TZ_CN = timezone(timedelta(hours=8))

# 仓库根：src/services/astock_harness.py -> parents[2]
REPO_ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = REPO_ROOT / "reports" / "astock"

# 页面 → harness 技能映射（ask 为对话式，无固定技能）。
PAGE_SKILL: Dict[str, Optional[str]] = {
    "analyze": "astock-analyze",
    "review": "astock-review",
    "screen": "astock-screen",
    "ask": None,
}

# 无输入技能页的报告文件名约定（SKILL Step 4）：用于在并发场景下把本页产物
# 与其它页产物区分开，避免「最新 md」兜底串台。
_PAGE_REPORT_PATTERNS: Dict[str, list] = {
    "review": ["review.md"],
    "screen": ["screen-*.md", "screen.md"],
}

# 需要 A 股个股代码作为输入的页面。
_CODE_PAGES = {"analyze"}
# 自由文本输入的页面。
_FREEFORM_PAGES = {"ask"}

_DISCLAIMER = "（仅 A 股、研究参考、非投资建议）"


# --- 异常 ---------------------------------------------------------------

class HarnessInputError(ValueError):
    """页面输入非法（非 A 股代码 / 缺必填输入 / 未知页面）。"""


class HarnessTimeout(Exception):
    """claude 子进程执行超时。"""


# --- 配置（运行时读取 env，便于测试覆盖）-------------------------------

def claude_bin() -> str:
    """claude 可执行文件，默认 ``claude``，可用 ``CLAUDE_BIN`` 覆盖。"""
    return os.getenv("CLAUDE_BIN") or "claude"


def is_harness_available() -> bool:
    """claude CLI 是否可用（在 PATH 或为可执行绝对路径）。"""
    return shutil.which(claude_bin()) is not None


def permission_mode() -> str:
    """headless claude 的权限模式。

    headless（``-p``）下无法应答交互式权限提示，必须用非交互模式，否则技能首个
    工具调用就会卡住。默认 ``bypassPermissions``（本地研究工具，harness 工具读多写少且
    范围受限）；可用 ``CLAUDE_PERMISSION_MODE`` 覆盖。
    """
    return os.getenv("CLAUDE_PERMISSION_MODE") or "bypassPermissions"


def _subprocess_env() -> dict:
    """子进程环境：把仓库 ``.venv/bin`` 置于 PATH 最前。

    技能内部以 ``python -m scripts.astock.*`` 调用工具，需要项目依赖（pandas 等）。
    不注入则裸 ``python`` 可能缺依赖。``.venv`` 不存在时按原环境运行。
    """
    env = dict(os.environ)
    venv_bin = REPO_ROOT / ".venv" / "bin"
    if venv_bin.is_dir():
        env["PATH"] = f"{venv_bin}{os.pathsep}{env.get('PATH', '')}"
    return env


def _default_max_concurrency() -> int:
    try:
        return max(1, int(os.getenv("ASTOCK_HARNESS_MAX_CONCURRENCY", "2")))
    except (TypeError, ValueError):
        return 2


def _default_timeout() -> float:
    try:
        return float(os.getenv("ASTOCK_HARNESS_TIMEOUT", "1200"))
    except (TypeError, ValueError):
        return 1200.0


# --- A 股校验 -----------------------------------------------------------

def is_ashare(code: str) -> bool:
    """判断 ``code`` 是否为 A 股代码；任何异常都视为非 A 股。"""
    try:
        return get_market_for_stock(normalize_stock_code(code)) == "cn"
    except Exception:
        return False


# --- 输入校验 + prompt 构造 --------------------------------------------

@dataclass
class NormalizedRequest:
    page: str
    skill: Optional[str]
    code: Optional[str]
    question: Optional[str]
    prompt: str


def validate_and_build(page: str, input_text: Optional[str]) -> NormalizedRequest:
    """校验页面与输入，构造交给 ``claude -p`` 的 prompt。

    输入只作为 prompt 文本拼入固定模板，不进入任何 shell。
    """
    if page not in PAGE_SKILL:
        raise HarnessInputError(f"unknown_page:{page}")

    skill = PAGE_SKILL[page]
    text = (input_text or "").strip()

    if page in _CODE_PAGES:
        if not text:
            raise HarnessInputError("missing_code")
        if not is_ashare(text):
            raise HarnessInputError(f"not_ashare:{text}")
        # Web 是交互式入口：要求 inline 完成，避免技能默认的 Workflow 多 agent 扇出
        # 导致单次请求长达十几分钟。报告固定保存到标准路径，便于精确定位。
        prompt = (
            f"请执行 {skill} 技能，分析 A 股 {text}。"
            f"为控制交互延迟，请直接 inline 完成，不要调用 Workflow 工具："
            f"按技能剧本取数→多镜头判断→主动证伪→裁决，"
            f"并把决策仪表盘报告保存到 reports/astock/<当日日期 date +%F>/{text}.md"
            f"{_DISCLAIMER}。"
        )
        return NormalizedRequest(page=page, skill=skill, code=text, question=None, prompt=prompt)

    if page in _FREEFORM_PAGES:
        if not text:
            raise HarnessInputError("missing_question")
        return NormalizedRequest(page=page, skill=None, code=None, question=text, prompt=text)

    # review / screen：无需输入，按技能剧本执行。
    # Web 交互式入口：要求 inline + 精简，避免逐只标的/全市场扇出成多 agent Workflow 导致超时。
    prompt = (
        f"请执行 {skill} 技能，按技能剧本完成分析，"
        f"并把报告保存到 reports/astock/<当日日期 date +%F>/ 下。"
        f"为控制交互延迟，请直接 inline 顺序完成，不要调用 Workflow 工具；"
        f"内容保持精简、要点式（每只标的/每个候选给要点即可，不逐只展开完整长篇）"
        f"{_DISCLAIMER}。"
    )
    return NormalizedRequest(page=page, skill=skill, code=None, question=None, prompt=prompt)


# --- 子进程执行 ---------------------------------------------------------

@dataclass
class RunResult:
    returncode: int
    stdout: str
    stderr: str


RunnerFn = Callable[[str, float], RunResult]


def _default_runner(prompt: str, timeout: float) -> RunResult:
    """默认执行器：``claude -p <prompt>``（argv，绝不 shell 插值）。"""
    try:
        proc = subprocess.run(
            [claude_bin(), "-p", "--permission-mode", permission_mode(), prompt],
            cwd=str(REPO_ROOT),
            env=_subprocess_env(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:  # noqa: PERF203
        # 超时仍尽量保留已产出的部分输出，便于诊断卡在哪一步。
        partial_out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        partial_err = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        tail = _tail(partial_out + ("\n" + partial_err if partial_err else ""), 1500)
        msg = f"claude -p timed out after {timeout}s"
        if tail.strip():
            msg = f"{msg}\n--- 部分输出 ---\n{tail}"
        raise HarnessTimeout(msg) from exc
    return RunResult(returncode=proc.returncode, stdout=proc.stdout or "", stderr=proc.stderr or "")


# --- 作业 ---------------------------------------------------------------

def _now_iso() -> str:
    return datetime.now(_TZ_CN).isoformat()


def _today() -> str:
    return datetime.now(_TZ_CN).strftime("%Y-%m-%d")


@dataclass
class HarnessJob:
    id: str
    page: str
    input: Optional[str]
    status: str = "pending"  # pending | running | succeeded | failed
    created_at: str = field(default_factory=_now_iso)
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    report_date: Optional[str] = None
    report_name: Optional[str] = None
    result_text: Optional[str] = None
    error: Optional[str] = None
    log_tail: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "page": self.page,
            "input": self.input,
            "status": self.status,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "report_date": self.report_date,
            "report_name": self.report_name,
            "result_text": self.result_text,
            "error": self.error,
            "log_tail": self.log_tail,
        }


def _tail(text: str, limit: int = 2000) -> str:
    text = text or ""
    return text[-limit:]


class HarnessJobRegistry:
    """线程安全的 harness 作业注册表 + 后台线程池执行。"""

    def __init__(
        self,
        runner_fn: Optional[RunnerFn] = None,
        reports_dir: Optional[Path] = None,
        max_concurrency: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> None:
        self._runner = runner_fn or _default_runner
        self._reports_dir = Path(reports_dir) if reports_dir is not None else REPORTS_DIR
        self._timeout = timeout if timeout is not None else _default_timeout()
        self._jobs: Dict[str, HarnessJob] = {}
        self._events: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(
            max_workers=max_concurrency if max_concurrency is not None else _default_max_concurrency(),
            thread_name_prefix="astock-harness",
        )

    # -- 提交 / 查询 --

    def submit(self, page: str, input_text: Optional[str]) -> HarnessJob:
        # 入队前先校验，非法输入直接抛出（端点据此返回 400）。
        req = validate_and_build(page, input_text)
        job = HarnessJob(id=uuid.uuid4().hex, page=page, input=input_text)
        event = threading.Event()
        with self._lock:
            self._jobs[job.id] = job
            self._events[job.id] = event
        self._executor.submit(self._execute, job.id, req)
        return job

    def get(self, job_id: str) -> Optional[HarnessJob]:
        with self._lock:
            return self._jobs.get(job_id)

    def list(self, limit: int = 50) -> List[HarnessJob]:
        with self._lock:
            jobs = list(self._jobs.values())
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return jobs[:limit]

    def wait(self, job_id: str, timeout: Optional[float] = None) -> bool:
        """阻塞直到作业终态（主要供测试 / 同步场景）。返回是否已完成。"""
        with self._lock:
            event = self._events.get(job_id)
        if event is None:
            return False
        return event.wait(timeout)

    # -- 执行 --

    def _set(self, job_id: str, **fields) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return
            for key, value in fields.items():
                setattr(job, key, value)

    def _execute(self, job_id: str, req: NormalizedRequest) -> None:
        started = datetime.now(_TZ_CN)
        self._set(job_id, status="running", started_at=started.isoformat())
        try:
            result = self._runner(req.prompt, self._timeout)
        except HarnessTimeout as exc:
            self._set(
                job_id,
                status="failed",
                finished_at=_now_iso(),
                error=str(exc),
            )
            self._signal(job_id)
            return
        except Exception as exc:  # noqa: BLE001 - 单点失败不应吞掉，写入 job
            self._set(
                job_id,
                status="failed",
                finished_at=_now_iso(),
                error=f"harness_error:{exc}",
            )
            self._signal(job_id)
            return

        log_tail = _tail((result.stdout or "") + ("\n" + result.stderr if result.stderr else ""))
        if result.returncode != 0:
            self._set(
                job_id,
                status="failed",
                finished_at=_now_iso(),
                error=f"exit_{result.returncode}: {_tail(result.stderr, 500) or _tail(result.stdout, 500)}",
                log_tail=log_tail,
            )
            self._signal(job_id)
            return

        # 对话式页面（ask，无固定技能）：claude 的答案在 stdout，直接作为结果文本渲染。
        # 技能页面（analyze/review/screen）：产出是 reports/astock 下的报告文件。
        if req.skill is None:
            self._set(
                job_id,
                status="succeeded",
                finished_at=_now_iso(),
                result_text=(result.stdout or "").strip() or None,
                log_tail=log_tail,
            )
            self._signal(job_id)
            return

        report_date, report_name = self._resolve_report(req, started)
        self._set(
            job_id,
            status="succeeded",
            finished_at=_now_iso(),
            report_date=report_date,
            report_name=report_name,
            log_tail=log_tail,
        )
        self._signal(job_id)

    def _signal(self, job_id: str) -> None:
        with self._lock:
            event = self._events.get(job_id)
        if event is not None:
            event.set()

    def _resolve_report(self, req: NormalizedRequest, started: datetime):
        """在 ``reports/astock/<today>/`` 定位本次产出的报告。

        优先精确匹配 ``analyze_<code>.md``；否则取本次执行后修改的最新 *.md。
        返回 ``(date, name)``，找不到则 ``(today, None)``。
        """
        date = _today()
        day_dir = self._reports_dir / date
        if not day_dir.is_dir():
            return date, None

        # 仅认本次执行后写出的报告（容忍少量时钟误差），避免把上一轮的旧报告
        # 误当成本次产出——即使本次失败也不会展示陈旧报告。
        threshold = started.timestamp() - 2.0
        fresh = [
            p for p in day_dir.glob("*.md")
            if p.is_file() and p.stat().st_mtime >= threshold
        ]
        if not fresh:
            return date, None

        if req.code:
            # 技能约定文件名为 <code>.md（SKILL Step 4）；亦兼容旧 analyze_<code>.md。
            by_name = {p.name: p for p in fresh}
            for name in (f"{req.code}.md", f"analyze_{req.code}.md"):
                if name in by_name:
                    return date, name

        # 无输入技能页：优先匹配本页约定文件名，避免并发下与其它页产物串台。
        patterns = _PAGE_REPORT_PATTERNS.get(req.page)
        if patterns:
            matched = [p for p in fresh if any(fnmatch(p.name, pat) for pat in patterns)]
            if matched:
                return date, max(matched, key=lambda p: p.stat().st_mtime).name

        newest = max(fresh, key=lambda p: p.stat().st_mtime)
        return date, newest.name


# --- 单例 ---------------------------------------------------------------

_REGISTRY: Optional[HarnessJobRegistry] = None
_REGISTRY_LOCK = threading.Lock()


def get_harness_registry() -> HarnessJobRegistry:
    """返回进程内 harness 作业注册表单例。"""
    global _REGISTRY
    if _REGISTRY is None:
        with _REGISTRY_LOCK:
            if _REGISTRY is None:
                _REGISTRY = HarnessJobRegistry()
    return _REGISTRY
