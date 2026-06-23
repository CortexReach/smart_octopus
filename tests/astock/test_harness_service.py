# -*- coding: utf-8 -*-
"""Web → Claude CLI harness 桥接服务单测（离线、确定性，不真实调用 claude）。"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import src.services.astock_harness as H

_TZ_CN = timezone(timedelta(hours=8))


# --- validate_and_build -------------------------------------------------

def test_build_prompt_analyze_ashare():
    req = H.validate_and_build("analyze", "600519")
    assert req.skill == "astock-analyze"
    assert req.code == "600519"
    assert "astock-analyze" in req.prompt
    assert "600519" in req.prompt


def test_analyze_rejects_non_ashare():
    with pytest.raises(H.HarnessInputError) as ei:
        H.validate_and_build("analyze", "AAPL")
    assert "not_ashare" in str(ei.value)


def test_analyze_requires_code():
    with pytest.raises(H.HarnessInputError):
        H.validate_and_build("analyze", "")


def test_ask_is_freeform():
    req = H.validate_and_build("ask", "茅台现在能买吗")
    assert req.skill is None
    assert req.code is None
    assert req.prompt == "茅台现在能买吗"


def test_ask_requires_question():
    with pytest.raises(H.HarnessInputError):
        H.validate_and_build("ask", "   ")


def test_review_and_screen_take_no_input():
    r = H.validate_and_build("review", "")
    assert r.skill == "astock-review" and "astock-review" in r.prompt
    s = H.validate_and_build("screen", None)
    assert s.skill == "astock-screen" and "astock-screen" in s.prompt


def test_unknown_page_rejected():
    with pytest.raises(H.HarnessInputError):
        H.validate_and_build("nope", "x")


# --- availability -------------------------------------------------------

def test_is_harness_available(monkeypatch):
    monkeypatch.setattr(H.shutil, "which", lambda _b: "/usr/bin/claude")
    assert H.is_harness_available() is True
    monkeypatch.setattr(H.shutil, "which", lambda _b: None)
    assert H.is_harness_available() is False


# --- registry / runner --------------------------------------------------

def _today_dir(reports_dir: Path) -> Path:
    day = datetime.now(_TZ_CN).strftime("%Y-%m-%d")
    d = reports_dir / day
    d.mkdir(parents=True, exist_ok=True)
    return d


def test_registry_success_resolves_report(tmp_path):
    reports = tmp_path / "reports" / "astock"

    def fake_runner(prompt, timeout):
        # 模拟技能产出报告文件
        d = _today_dir(reports)
        (d / "analyze_600519.md").write_text("# 报告\n现价 1680", encoding="utf-8")
        return H.RunResult(returncode=0, stdout="done", stderr="")

    reg = H.HarnessJobRegistry(runner_fn=fake_runner, reports_dir=reports, max_concurrency=1)
    job = reg.submit("analyze", "600519")
    reg.wait(job.id, timeout=5)
    job = reg.get(job.id)
    assert job.status == "succeeded"
    assert job.report_name == "analyze_600519.md"
    assert job.report_date == datetime.now(_TZ_CN).strftime("%Y-%m-%d")


def test_registry_failure_records_stderr(tmp_path):
    def fake_runner(prompt, timeout):
        return H.RunResult(returncode=1, stdout="", stderr="boom")

    reg = H.HarnessJobRegistry(runner_fn=fake_runner, reports_dir=tmp_path, max_concurrency=1)
    job = reg.submit("screen", None)
    reg.wait(job.id, timeout=5)
    job = reg.get(job.id)
    assert job.status == "failed"
    assert "boom" in (job.error or "")


def test_registry_timeout(tmp_path):
    def fake_runner(prompt, timeout):
        raise H.HarnessTimeout("timed out")

    reg = H.HarnessJobRegistry(runner_fn=fake_runner, reports_dir=tmp_path, max_concurrency=1)
    job = reg.submit("review", "")
    reg.wait(job.id, timeout=5)
    job = reg.get(job.id)
    assert job.status == "failed"
    assert "timeout" in (job.error or "").lower() or "timed out" in (job.error or "").lower()


def test_registry_success_without_report(tmp_path):
    reports = tmp_path / "reports" / "astock"
    reports.mkdir(parents=True, exist_ok=True)

    def fake_runner(prompt, timeout):
        return H.RunResult(returncode=0, stdout="no file written", stderr="")

    reg = H.HarnessJobRegistry(runner_fn=fake_runner, reports_dir=reports, max_concurrency=1)
    job = reg.submit("analyze", "600519")
    reg.wait(job.id, timeout=5)
    job = reg.get(job.id)
    assert job.status == "succeeded"
    assert job.report_name is None


def test_registry_ask_returns_stdout_as_result_text(tmp_path):
    def fake_runner(prompt, timeout):
        return H.RunResult(returncode=0, stdout="# 答案\n茅台估值合理", stderr="")

    reg = H.HarnessJobRegistry(runner_fn=fake_runner, reports_dir=tmp_path, max_concurrency=1)
    job = reg.submit("ask", "茅台贵吗")
    reg.wait(job.id, timeout=5)
    job = reg.get(job.id)
    assert job.status == "succeeded"
    assert job.result_text == "# 答案\n茅台估值合理"
    assert job.report_name is None


def test_resolve_report_page_aware_under_concurrency(tmp_path):
    # 并发场景：今日目录同时有 review.md 与 screen-*.md，各页应认领自己的产物。
    reports = tmp_path / "reports" / "astock"
    day = _today_dir(reports)
    (day / "review.md").write_text("# 复盘", encoding="utf-8")
    (day / "screen-0930.md").write_text("# 扫描", encoding="utf-8")

    reg = H.HarnessJobRegistry(runner_fn=lambda p, t: H.RunResult(0, "", ""), reports_dir=reports)
    early = datetime.now(_TZ_CN) - timedelta(seconds=30)

    rev = H.validate_and_build("review", "")
    assert reg._resolve_report(rev, early) == (datetime.now(_TZ_CN).strftime("%Y-%m-%d"), "review.md")

    scr = H.validate_and_build("screen", None)
    assert reg._resolve_report(scr, early) == (datetime.now(_TZ_CN).strftime("%Y-%m-%d"), "screen-0930.md")


def test_registry_rejects_bad_input_before_scheduling(tmp_path):
    reg = H.HarnessJobRegistry(runner_fn=lambda p, t: H.RunResult(0, "", ""), reports_dir=tmp_path)
    with pytest.raises(H.HarnessInputError):
        reg.submit("analyze", "AAPL")


def test_to_dict_shape(tmp_path):
    reg = H.HarnessJobRegistry(runner_fn=lambda p, t: H.RunResult(0, "", ""), reports_dir=tmp_path)
    job = reg.submit("screen", None)
    reg.wait(job.id, timeout=5)
    d = reg.get(job.id).to_dict()
    for key in ("id", "page", "status", "created_at", "report_date", "report_name", "error"):
        assert key in d
