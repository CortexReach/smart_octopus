"""Optional LLM layer — discovery-grade news classification + candidate ranking.

Uses litellm, configured from the host-injected ``context["llm"]`` and the runtime env vars
the host sets. Everything here is best-effort: if no model/key is available, callers fall
back to mechanical results.
"""
from __future__ import annotations

from .bridge import complete, resolve_model, resolve_backend, llm_available

__all__ = ["complete", "resolve_model", "resolve_backend", "llm_available"]
