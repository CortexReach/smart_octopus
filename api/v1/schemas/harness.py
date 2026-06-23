# -*- coding: utf-8 -*-
"""Pydantic schemas for the Web → Claude CLI harness bridge."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class HarnessRunRequest(BaseModel):
    page: str = Field(..., description="触发页面：analyze | ask | review | screen")
    input: Optional[str] = Field(None, description="页面输入（analyze=A股代码，ask=自由文本，review/screen 可空）")


class HarnessJobResponse(BaseModel):
    id: str
    page: str
    input: Optional[str] = None
    status: str  # pending | running | succeeded | failed
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    report_date: Optional[str] = None
    report_name: Optional[str] = None
    result_text: Optional[str] = None
    error: Optional[str] = None
    log_tail: Optional[str] = None
