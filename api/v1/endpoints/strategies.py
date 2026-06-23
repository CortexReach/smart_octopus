# -*- coding: utf-8 -*-
"""
===================================
自定义策略（技能）管理接口
===================================

职责：
1. 列出内置 + 自定义策略（内置只读，自定义可增删改）
2. 自定义策略的 CRUD 与校验

内置策略来源 repo-root ``strategies/*.yaml``，只读；
自定义策略目录来自 ``get_config().agent_skill_dir``，回退到
``config/astock/my_strategies``。
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import List, Tuple

from fastapi import APIRouter

from api.v1.errors import api_error
from api.v1.schemas.strategies import (
    StrategyDeleteResponse,
    StrategyDetail,
    StrategyItem,
    StrategyListResponse,
    StrategyValidateResponse,
    StrategyWriteRequest,
)
from src.agent.skills.base import (
    VALID_USAGES,
    Skill,
    load_skill_from_yaml,
    load_skills_from_directory,
)
from src.config import get_config

router = APIRouter()

_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# 复用 skills.base 暴露的权威集合，避免重复定义漂移。
_VALID_USAGES = VALID_USAGES


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _builtin_dir() -> Path:
    return _repo_root() / "strategies"


def _custom_dir() -> Path:
    cfg = get_config()
    d = cfg.agent_skill_dir or str(
        _repo_root() / "config" / "astock" / "my_strategies"
    )
    return Path(d)


def _skill_to_item(skill: Skill, builtin: bool) -> StrategyItem:
    return StrategyItem(
        name=skill.name,
        display_name=skill.display_name,
        description=skill.description,
        category=skill.category,
        usage=skill.usage,
        core_rules=list(skill.core_rules or []),
        required_tools=list(skill.required_tools or []),
        aliases=list(skill.aliases or []),
        market_regimes=list(skill.market_regimes or []),
        builtin=builtin,
        editable=not builtin,
    )


def _skill_to_detail(skill: Skill, builtin: bool) -> StrategyDetail:
    item = _skill_to_item(skill, builtin)
    return StrategyDetail(**item.model_dump(), instructions=skill.instructions)


def _req_to_detail(req: StrategyWriteRequest) -> StrategyDetail:
    """从写入请求直接构造 detail（自定义策略，可编辑）。"""
    return StrategyDetail(
        name=req.name,
        display_name=req.display_name,
        description=req.description,
        category=req.category,
        usage=req.usage,
        core_rules=list(req.core_rules),
        required_tools=list(req.required_tools),
        aliases=list(req.aliases),
        market_regimes=list(req.market_regimes),
        builtin=False,
        editable=True,
        instructions=req.instructions,
    )


def _load_all() -> List[Tuple[Skill, bool]]:
    """加载内置 + 自定义策略；自定义按 name 覆盖内置（自定义可编辑）。"""
    by_name: dict[str, Tuple[Skill, bool]] = {}
    for skill in load_skills_from_directory(_builtin_dir()):
        by_name[skill.name] = (skill, True)
    custom = _custom_dir()
    if custom.is_dir():
        for skill in load_skills_from_directory(custom):
            by_name[skill.name] = (skill, False)
    return list(by_name.values())


def _builtin_names() -> set:
    return {s.name for s in load_skills_from_directory(_builtin_dir())}


def _custom_path(name: str) -> Path:
    return _custom_dir() / f"{name}.yaml"


def _to_yaml(req: StrategyWriteRequest) -> str:
    import yaml

    payload = {
        "name": req.name,
        "display_name": req.display_name,
        "description": req.description,
        "category": req.category,
        "usage": req.usage,
        "core_rules": list(req.core_rules),
        "required_tools": list(req.required_tools),
        "aliases": list(req.aliases),
        "market_regimes": list(req.market_regimes),
        "instructions": req.instructions,
    }
    return yaml.safe_dump(payload, allow_unicode=True, sort_keys=False)


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


@router.get("", response_model=StrategyListResponse)
async def list_strategies() -> StrategyListResponse:
    items = [_skill_to_item(skill, builtin) for skill, builtin in _load_all()]
    items.sort(key=lambda it: it.name)
    return StrategyListResponse(strategies=items)


@router.post("/validate", response_model=StrategyValidateResponse)
async def validate_strategy(req: StrategyWriteRequest) -> StrategyValidateResponse:
    errors: List[str] = []
    if req.usage not in _VALID_USAGES:
        errors.append(
            f"usage 取值非法：{req.usage}（应为 {sorted(_VALID_USAGES)} 之一）"
        )

    # 必填字段的友好校验：直接给出字段级中文提示，避免把底层临时文件名
    # 透出给用户（loader 的异常信息里会带 tmp*.yaml 路径）。
    field_labels = {
        "name": "name（唯一标识）",
        "display_name": "显示名称",
        "instructions": "策略指令（instructions）",
    }
    for fld, label in field_labels.items():
        if not (getattr(req, fld, "") or "").strip():
            errors.append(f"缺少必填字段：{label}")

    if req.name and not _NAME_RE.match(req.name):
        errors.append(
            f"非法策略名：{req.name}（需以小写字母开头，仅含小写字母、数字、下划线）"
        )

    if errors:
        return StrategyValidateResponse(valid=False, errors=errors)

    tmp_name = ""
    try:
        # description 在本接口契约里可为空（schema 默认 ""），但 loader 要求
        # 必填字段非空。校验时为空描述补占位符，避免误报结构错误。
        probe = req.model_copy(
            update={"description": req.description or "（无描述）"}
        )
        content = _to_yaml(probe)
        fd, tmp_name = tempfile.mkstemp(suffix=".yaml")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(content)
            load_skill_from_yaml(tmp_name)
        finally:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
    except Exception as exc:  # noqa: BLE001 - surface as validation error
        msg = str(exc)
        # 清理内部临时文件名，避免泄漏实现细节（含目录前缀，不只 basename）。
        if tmp_name:
            msg = msg.replace(tmp_name, "策略定义").replace(
                os.path.basename(tmp_name), "策略定义"
            )
        errors.append(msg)
    return StrategyValidateResponse(valid=not errors, errors=errors)


@router.get("/{name}", response_model=StrategyDetail)
async def get_strategy(name: str) -> StrategyDetail:
    for skill, builtin in _load_all():
        if skill.name == name:
            return _skill_to_detail(skill, builtin)
    raise api_error(404, "not_found", f"策略不存在：{name}")


@router.post("", response_model=StrategyDetail)
async def create_strategy(req: StrategyWriteRequest) -> StrategyDetail:
    if not _NAME_RE.match(req.name):
        raise api_error(400, "invalid_name", f"非法策略名：{req.name}")
    if req.usage not in _VALID_USAGES:
        raise api_error(400, "invalid_usage", f"非法 usage：{req.usage}")
    if req.name in _builtin_names():
        raise api_error(409, "conflict", f"内置策略名已占用：{req.name}")
    if _custom_path(req.name).exists():
        raise api_error(409, "conflict", f"自定义策略已存在：{req.name}")
    _atomic_write(_custom_path(req.name), _to_yaml(req))
    return _req_to_detail(req)


@router.put("/{name}", response_model=StrategyDetail)
async def update_strategy(name: str, req: StrategyWriteRequest) -> StrategyDetail:
    if not _NAME_RE.match(name):
        raise api_error(400, "invalid_name", f"非法策略名：{name}")
    if req.usage not in _VALID_USAGES:
        raise api_error(400, "invalid_usage", f"非法 usage：{req.usage}")
    path = _custom_path(name)
    if not path.exists():
        if name in _builtin_names():
            raise api_error(409, "builtin_readonly", f"内置策略只读：{name}")
        raise api_error(404, "not_found", f"自定义策略不存在：{name}")
    write_req = req.model_copy(update={"name": name})
    _atomic_write(path, _to_yaml(write_req))
    return _req_to_detail(write_req)


@router.delete("/{name}", response_model=StrategyDeleteResponse)
async def delete_strategy(name: str) -> StrategyDeleteResponse:
    if not _NAME_RE.match(name):
        raise api_error(400, "invalid_name", f"非法策略名：{name}")
    path = _custom_path(name)
    if not path.exists():
        if name in _builtin_names():
            raise api_error(409, "builtin_readonly", f"内置策略只读：{name}")
        raise api_error(404, "not_found", f"自定义策略不存在：{name}")
    path.unlink()
    return StrategyDeleteResponse(deleted=name)
