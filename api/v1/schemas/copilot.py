# -*- coding: utf-8 -*-
"""Pydantic schemas for copilot read-only artifacts."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class PaperPosition(BaseModel):
    code: str
    qty: int
    avg_cost: float
    strategy: Optional[str] = None
    last_mark: Optional[float] = None
    unrealized: Optional[float] = None


class PaperPortfolioResponse(BaseModel):
    cash: float
    initial_cash: float
    positions: list[PaperPosition] = Field(default_factory=list)
    trades: list[dict] = Field(default_factory=list)
    total_unrealized: Optional[float] = None
    marked_at: Optional[str] = None


class JournalBucket(BaseModel):
    label: str
    low: float
    high: float
    count: int
    hits: Optional[int] = None
    hit_rate: Optional[float] = None


class CalibrationResponse(BaseModel):
    count: int
    buckets: list[JournalBucket] = Field(default_factory=list)
    scored: bool = False


class ReportsResponse(BaseModel):
    dates: list[str] = Field(default_factory=list)
    date: Optional[str] = None
    reports: list[dict] = Field(default_factory=list)
