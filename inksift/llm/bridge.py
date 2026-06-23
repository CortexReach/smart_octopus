"""litellm bridge — resolve model/keys from injected config + env, run completions.

The host (smart_octopus) injects ``context["llm"]`` (model, fallback_models, temperature,
channels, model_list) and sets runtime env vars (LITELLM_MODEL, GEMINI_API_KEYS,
OPENAI_API_KEYS, OPENAI_BASE_URL, ...). litellm expects singular provider keys
(GEMINI_API_KEY, ...), so we normalise plural -> singular before calling.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional

from . import claude_cli

# Map model prefix -> (singular env, plural env) provider key names.
_PROVIDER_KEYS = {
    "gemini": ("GEMINI_API_KEY", "GEMINI_API_KEYS"),
    "vertex_ai": ("GEMINI_API_KEY", "GEMINI_API_KEYS"),
    "openai": ("OPENAI_API_KEY", "OPENAI_API_KEYS"),
    "deepseek": ("DEEPSEEK_API_KEY", "DEEPSEEK_API_KEYS"),
    "anthropic": ("ANTHROPIC_API_KEY", "ANTHROPIC_API_KEYS"),
}


def resolve_model(context: Optional[Dict[str, Any]]) -> Optional[str]:
    llm = (context or {}).get("llm") or {} if isinstance(context, dict) else {}
    model = llm.get("model") or os.getenv("LITELLM_MODEL")
    return str(model) if model else None


def _provider_of(model: str) -> str:
    return model.split("/", 1)[0] if "/" in model else "openai"


def _normalize_provider_keys(model: str) -> None:
    """Populate the singular provider env key from the host's plural one if needed."""
    provider = _provider_of(model)
    pair = _PROVIDER_KEYS.get(provider)
    if not pair:
        return
    singular, plural = pair
    if not os.getenv(singular):
        raw = os.getenv(plural, "")
        first = next((p.strip() for p in re.split(r"[,\n]", raw) if p.strip()), "")
        if first:
            os.environ[singular] = first


def resolve_backend(context: Optional[Dict[str, Any]]) -> Optional[str]:
    """Pick the LLM backend: ``"claude_cli"`` | ``"litellm"`` | ``None`` (none usable).

    Controlled by ``INKSIFT_LLM_BACKEND`` (``auto`` | ``claude_cli`` | ``litellm``):
    - ``claude_cli`` / ``litellm``: force that backend (or ``None`` if unavailable).
    - ``auto`` (default): use a configured API model when present (respects host LLM config);
      otherwise fall back to the Claude CLI when it is installed. So a deployment with no API
      key but a logged-in ``claude`` CLI runs the LLM step for free on the subscription.
    """
    pref = (os.getenv("INKSIFT_LLM_BACKEND") or "auto").strip().lower()
    has_api = resolve_model(context) is not None
    cli = claude_cli.is_available()

    if pref == "claude_cli":
        return "claude_cli" if cli else None
    if pref == "litellm":
        return "litellm" if has_api else None
    # auto
    if has_api:
        return "litellm"
    if cli:
        return "claude_cli"
    return None


def llm_available(context: Optional[Dict[str, Any]]) -> bool:
    return resolve_backend(context) is not None


def complete(messages: List[Dict[str, str]], *, context: Optional[Dict[str, Any]] = None,
             temperature: float = 0.3, max_tokens: int = 2000, timeout: int = 90) -> str:
    """Run a chat completion and return the text content. Raises on any failure."""
    backend = resolve_backend(context)
    if backend == "claude_cli":
        return claude_cli.complete(messages, timeout=timeout)
    if backend == "litellm":
        return _complete_litellm(messages, context=context, temperature=temperature,
                                 max_tokens=max_tokens, timeout=timeout)
    raise RuntimeError(
        "no LLM backend available (configure an API model, or install the claude CLI "
        "and set INKSIFT_LLM_BACKEND=claude_cli)"
    )


def _complete_litellm(messages: List[Dict[str, str]], *, context: Optional[Dict[str, Any]] = None,
                      temperature: float = 0.3, max_tokens: int = 2000, timeout: int = 90) -> str:
    model = resolve_model(context)
    if not model:
        raise RuntimeError("no LLM model configured (context['llm']['model'] / LITELLM_MODEL)")
    _normalize_provider_keys(model)

    import litellm

    llm = (context or {}).get("llm") or {} if isinstance(context, dict) else {}
    kwargs: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": llm.get("temperature", temperature),
        "max_tokens": max_tokens,
        "timeout": timeout,
    }
    base = os.getenv("OPENAI_BASE_URL")
    if base and _provider_of(model) == "openai":
        kwargs["api_base"] = base

    resp = litellm.completion(**kwargs)
    return resp["choices"][0]["message"]["content"] or ""


def _first_json_span(t: str) -> Optional[str]:
    """Return the first balanced ``{...}``/``[...]`` span, skipping string contents.

    Unlike a greedy regex (which over-matches across multiple blobs) or a non-greedy one
    (which stops at the first inner bracket and breaks nested JSON), this tracks brace depth
    and string state, so it extracts exactly the first complete JSON value.
    """
    for i, ch in enumerate(t):
        if ch not in "[{":
            continue
        close = "]" if ch == "[" else "}"
        depth = 0
        in_str = esc = False
        for j in range(i, len(t)):
            c = t[j]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == ch:
                depth += 1
            elif c == close:
                depth -= 1
                if depth == 0:
                    return t[i:j + 1]
        break  # opener found but never balanced
    return None


def parse_json(text: str) -> Any:
    """Extract the first JSON object/array from a (possibly fenced) model response."""
    if not text:
        raise ValueError("empty LLM response")
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z]*\n?", "", t)
        t = re.sub(r"\n?```$", "", t).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        span = _first_json_span(t)
        if span is None:
            raise
        return json.loads(span)


__all__ = ["complete", "resolve_model", "llm_available", "parse_json"]
