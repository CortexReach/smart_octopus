# -*- coding: utf-8 -*-
"""
===================================
Web → Claude CLI harness 桥接接口
===================================

把 Web 页面的分析请求重接到本机 ``claude`` CLI（A 股 harness 大脑）：

- ``POST /run``：校验输入 → 后台异步触发对应 ``astock-*`` 技能 → 返回作业 id。
- ``GET /jobs/{id}``：查询作业状态；成功后带 ``report_date``/``report_name``，
  前端用 Copilot 既有 ``/copilot/reports`` 接口取该报告 markdown 渲染。
- ``GET /jobs``：最近作业列表（调试 / 历史）。

claude 不可用时直接 503，**绝不静默回退**到旧 LLM 流水线。
仅供研究学习，不构成投资建议。
"""

from __future__ import annotations

from fastapi import APIRouter

from api.v1.errors import api_error
from api.v1.schemas.harness import HarnessJobResponse, HarnessRunRequest
from src.services.astock_harness import (
    HarnessInputError,
    get_harness_registry,
    is_harness_available,
)

router = APIRouter()


@router.post("/run", response_model=HarnessJobResponse)
async def run_harness(req: HarnessRunRequest) -> HarnessJobResponse:
    if not is_harness_available():
        raise api_error(
            503,
            "harness_unavailable",
            "claude harness 不可用：未找到 claude CLI（可配置 CLAUDE_BIN）。",
        )
    try:
        job = get_harness_registry().submit(req.page, req.input)
    except HarnessInputError as exc:
        raise api_error(400, str(exc), f"输入无法用于 harness 分析：{exc}")
    return HarnessJobResponse(**job.to_dict())


@router.get("/jobs/{job_id}", response_model=HarnessJobResponse)
async def get_harness_job(job_id: str) -> HarnessJobResponse:
    job = get_harness_registry().get(job_id)
    if job is None:
        raise api_error(404, "job_not_found", f"未找到 harness 作业：{job_id}")
    return HarnessJobResponse(**job.to_dict())


@router.get("/jobs", response_model=list[HarnessJobResponse])
async def list_harness_jobs() -> list[HarnessJobResponse]:
    return [HarnessJobResponse(**j.to_dict()) for j in get_harness_registry().list()]
