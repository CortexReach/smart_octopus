"""Tests for the InkSift LLM backend selection + the Claude CLI runner (offline)."""
from __future__ import annotations

import stat

import pytest

from inksift.llm import bridge
from inksift.llm import claude_cli


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in ("INKSIFT_LLM_BACKEND", "LITELLM_MODEL", "INKSIFT_LLM_CLI_MODEL",
              "CLAUDE_BIN", "CLAUDE_PERMISSION_MODE"):
        monkeypatch.delenv(k, raising=False)


def _ctx(model=None):
    return {"llm": {"model": model}} if model else {"llm": {}}


# ---------------------------------------------------------------- resolve_backend
def test_backend_litellm_when_api_model_present(monkeypatch):
    monkeypatch.setattr(claude_cli, "is_available", lambda: True)
    assert bridge.resolve_backend(_ctx("gemini/gemini-2.5-flash")) == "litellm"  # auto prefers API


def test_backend_auto_uses_cli_when_no_api_model(monkeypatch):
    monkeypatch.setattr(claude_cli, "is_available", lambda: True)
    assert bridge.resolve_backend(_ctx()) == "claude_cli"


def test_backend_auto_none_when_nothing_available(monkeypatch):
    monkeypatch.setattr(claude_cli, "is_available", lambda: False)
    assert bridge.resolve_backend(_ctx()) is None
    assert bridge.llm_available(_ctx()) is False


def test_backend_force_claude_cli(monkeypatch):
    monkeypatch.setenv("INKSIFT_LLM_BACKEND", "claude_cli")
    monkeypatch.setattr(claude_cli, "is_available", lambda: True)
    # forced even when an API model is configured (cost-saving override)
    assert bridge.resolve_backend(_ctx("gemini/gemini-2.5-flash")) == "claude_cli"
    monkeypatch.setattr(claude_cli, "is_available", lambda: False)
    assert bridge.resolve_backend(_ctx("gemini/gemini-2.5-flash")) is None


def test_backend_force_litellm(monkeypatch):
    monkeypatch.setenv("INKSIFT_LLM_BACKEND", "litellm")
    monkeypatch.setattr(claude_cli, "is_available", lambda: True)
    assert bridge.resolve_backend(_ctx("openai/gpt-4o-mini")) == "litellm"
    assert bridge.resolve_backend(_ctx()) is None  # no model -> not usable


# ---------------------------------------------------------------- claude_cli runner
def _fake_claude(tmp_path, body: str):
    p = tmp_path / "claude"
    p.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return p


def test_claude_cli_complete_parses_json_result(tmp_path, monkeypatch):
    fake = _fake_claude(tmp_path, "echo '{\"type\":\"result\",\"result\":\"ranked ok\",\"is_error\":false}'")
    monkeypatch.setenv("CLAUDE_BIN", str(fake))
    out = claude_cli.complete([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}])
    assert out == "ranked ok"


def test_claude_cli_complete_raises_on_error_flag(tmp_path, monkeypatch):
    fake = _fake_claude(tmp_path, "echo '{\"type\":\"result\",\"result\":\"boom\",\"is_error\":true}'")
    monkeypatch.setenv("CLAUDE_BIN", str(fake))
    with pytest.raises(RuntimeError):
        claude_cli.complete([{"role": "user", "content": "u"}])


def test_claude_cli_unavailable_raises(monkeypatch):
    monkeypatch.setattr(claude_cli, "is_available", lambda: False)
    with pytest.raises(RuntimeError):
        claude_cli.complete([{"role": "user", "content": "u"}])


def test_claude_cli_rejects_non_json(tmp_path, monkeypatch):
    fake = _fake_claude(tmp_path, "echo 'not json at all'")
    monkeypatch.setenv("CLAUDE_BIN", str(fake))
    with pytest.raises(RuntimeError, match="non-JSON"):
        claude_cli.complete([{"role": "user", "content": "u"}])


def test_claude_cli_rejects_missing_result(tmp_path, monkeypatch):
    fake = _fake_claude(tmp_path, "echo '{\"type\":\"result\",\"is_error\":false}'")
    monkeypatch.setenv("CLAUDE_BIN", str(fake))
    with pytest.raises(RuntimeError, match="result"):
        claude_cli.complete([{"role": "user", "content": "u"}])


def test_claude_cli_rejects_non_boolean_is_error(tmp_path, monkeypatch):
    # string "false" must NOT be silently treated as a successful (falsy) flag
    fake = _fake_claude(tmp_path, "echo '{\"type\":\"result\",\"result\":\"x\",\"is_error\":\"false\"}'")
    monkeypatch.setenv("CLAUDE_BIN", str(fake))
    with pytest.raises(RuntimeError, match="is_error"):
        claude_cli.complete([{"role": "user", "content": "u"}])


def test_claude_cli_routes_system_message_to_flag(tmp_path, monkeypatch):
    # system turns go to --append-system-prompt, not folded into the -p user prompt
    body = ('case "$*" in *--append-system-prompt*) R=HAS_SYS;; *) R=NO_SYS;; esac\n'
            'echo "{\\"type\\":\\"result\\",\\"result\\":\\"$R\\",\\"is_error\\":false}"')
    fake = _fake_claude(tmp_path, body)
    monkeypatch.setenv("CLAUDE_BIN", str(fake))
    with_sys = claude_cli.complete([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}])
    without_sys = claude_cli.complete([{"role": "user", "content": "u"}])
    assert with_sys == "HAS_SYS"
    assert without_sys == "NO_SYS"


# ---------------------------------------------------------------- parse_json robustness
def test_parse_json_handles_nested_object():
    assert bridge.parse_json('{"a":{"b":[1,2]},"c":3}') == {"a": {"b": [1, 2]}, "c": 3}


def test_parse_json_extracts_first_blob_amid_garbage():
    # greedy regex would over-match to the last brace; balanced scan stops at the first value
    assert bridge.parse_json('noise {"a":1} junk {"b":2}') == {"a": 1}


def test_parse_json_array_with_nested_arrays():
    out = bridge.parse_json('prefix [{"x":[1,2]},{"y":3}] suffix')
    assert out == [{"x": [1, 2]}, {"y": 3}]


def test_parse_json_handles_fenced_block():
    assert bridge.parse_json('```json\n{"ok":true}\n```') == {"ok": True}


# ---------------------------------------------------------------- bridge routing
def test_complete_routes_to_claude_cli(monkeypatch):
    monkeypatch.setattr(claude_cli, "is_available", lambda: True)
    monkeypatch.setattr(claude_cli, "complete", lambda messages, timeout=None: "from-cli")
    out = bridge.complete([{"role": "user", "content": "hi"}], context=_ctx())
    assert out == "from-cli"


def test_complete_raises_when_no_backend(monkeypatch):
    monkeypatch.setattr(claude_cli, "is_available", lambda: False)
    with pytest.raises(RuntimeError):
        bridge.complete([{"role": "user", "content": "hi"}], context=_ctx())
