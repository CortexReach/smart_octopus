"""Claude Code CLI (`claude -p`) as an LLM backend.

Runs a single headless turn via the local `claude` binary, so completions bill against the
Claude subscription (flat-rate) instead of per-token API. Available only where `claude` is
installed and logged in (your machine — not Docker/CI), so callers must keep a fallback.

Honors the same env conventions as the host harness so behaviour matches:
- ``CLAUDE_BIN``              the claude executable (default ``claude``)
- ``CLAUDE_PERMISSION_MODE``  headless permission mode (default ``bypassPermissions``)
- ``INKSIFT_LLM_CLI_MODEL`` optional cheaper model to pass via ``--model`` (e.g. a haiku tier)
- ``INKSIFT_LLM_CLI_TIMEOUT`` per-call timeout seconds (default 180)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from typing import Dict, List, Optional


def claude_bin() -> str:
    return os.getenv("CLAUDE_BIN") or "claude"


def is_available() -> bool:
    """True when the claude CLI is resolvable on PATH (or an executable absolute path)."""
    return shutil.which(claude_bin()) is not None


def _permission_mode() -> str:
    return os.getenv("CLAUDE_PERMISSION_MODE") or "bypassPermissions"


def _timeout() -> float:
    try:
        return float(os.getenv("INKSIFT_LLM_CLI_TIMEOUT", "180"))
    except (TypeError, ValueError):
        return 180.0


def _split_messages(messages: List[Dict[str, str]]) -> tuple[str, str]:
    """Split chat messages into (system_prompt, user_prompt).

    `claude -p` takes a single user prompt plus a separate system prompt. System turns are
    routed to ``--append-system-prompt`` so instructions (e.g. JSON schemas) keep system-level
    weight instead of being buried in the user text; remaining turns fold into the prompt.
    """
    system_parts, user_parts = [], []
    for m in messages:
        content = (m.get("content") or "").strip()
        if not content:
            continue
        if m.get("role") == "system":
            system_parts.append(content)
        else:
            user_parts.append(content)
    return "\n\n".join(system_parts), "\n\n".join(user_parts)


def _parse_result(out: str) -> str:
    """Validate the `--output-format json` envelope and return the assistant text.

    Expected shape: ``{"type":"result","result":"...","is_error":bool,...}``. Raises
    ``RuntimeError`` on any structural deviation so callers degrade explicitly rather than
    forwarding a malformed envelope downstream.
    """
    try:
        data = json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"claude -p returned non-JSON output: {out[:160]}") from exc
    if not isinstance(data, dict):
        raise RuntimeError(f"claude -p returned unexpected JSON ({type(data).__name__}), expected object")
    is_error = data.get("is_error")
    if not isinstance(is_error, bool):
        raise RuntimeError(f"claude -p response has non-boolean is_error: {str(data.get('is_error'))[:80]}")
    if is_error:
        detail = data.get("result") if data.get("result") is not None else data.get("error")
        raise RuntimeError(f"claude -p reported error: {str(detail)[:160]}")
    result = data.get("result")
    if not isinstance(result, str):
        raise RuntimeError(f"claude -p response missing string 'result' field (got {type(result).__name__})")
    return result


def complete(messages: List[Dict[str, str]], *, timeout: Optional[float] = None) -> str:
    """Run one headless `claude -p` turn and return the assistant text. Raises on failure."""
    if not is_available():
        raise RuntimeError("claude CLI not available (set CLAUDE_BIN or install the claude CLI)")

    system_prompt, prompt = _split_messages(messages)
    cmd = [claude_bin(), "-p", "--permission-mode", _permission_mode(),
           "--output-format", "json"]
    if system_prompt:
        cmd += ["--append-system-prompt", system_prompt]
    model = (os.getenv("INKSIFT_LLM_CLI_MODEL") or "").strip()
    if model:
        cmd += ["--model", model]
    cmd.append(prompt)  # argv only — never shell interpolation

    proc = subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout or _timeout(), env=os.environ.copy())
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[:200]
        raise RuntimeError(f"claude -p failed (exit {proc.returncode}): {detail}")

    return _parse_result((proc.stdout or "").strip())


__all__ = ["complete", "is_available", "claude_bin"]
