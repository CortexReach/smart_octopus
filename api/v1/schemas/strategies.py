# -*- coding: utf-8 -*-
"""Pydantic schemas for custom strategy management."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StrategyItem(BaseModel):
    """List-level strategy metadata (no instructions body)."""

    model_config = ConfigDict(extra="ignore")

    name: str
    display_name: str
    description: str = ""
    category: str = "trend"
    usage: str = "analysis"
    core_rules: list[int] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    market_regimes: list[str] = Field(default_factory=list)
    builtin: bool
    editable: bool


class StrategyDetail(StrategyItem):
    """Full strategy including instructions body."""

    instructions: str = ""


class StrategyListResponse(BaseModel):
    strategies: list[StrategyItem]


class StrategyWriteRequest(BaseModel):
    """Create / update payload for a custom strategy.

    ``name`` 故意不在 schema 层加 pattern 约束：name 合法性统一由 endpoint 内的
    ``_NAME_RE`` 负责，使 ``/validate`` 能返回结构化的 ``{valid:false, errors:[...]}``
    友好提示（而非被 Pydantic 提前以 422 拒绝），create/update 则返回 400 invalid_name。
    """

    name: str
    display_name: str
    description: str = ""
    category: str = "trend"
    usage: str = "analysis"
    core_rules: list[int] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    market_regimes: list[str] = Field(default_factory=list)
    instructions: str


class StrategyValidateResponse(BaseModel):
    valid: bool
    errors: list[str] = Field(default_factory=list)


class StrategyDeleteResponse(BaseModel):
    deleted: str
