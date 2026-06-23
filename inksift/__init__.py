"""InkSift — open-source A-share screening engine (vendored in smart_octopus).

A self-contained, dependency-light candidate *discovery* engine. It produces ranked
screening candidates and hotspot themes; the host application (smart_octopus) performs the
deep per-stock analysis through injected ``context["octopus"]`` callbacks.

Public contract (consumed by smart_octopus ``src/services/inksift_service.py``):

- ``inksift.octopus_adapter``: ``get_status`` / ``list_strategies`` / ``screen``
- ``inksift.daily``: ``fetch_daily_history`` (monkey-patchable by the host)
- ``inksift.hotspot``: ``discover_hotspots`` / ``get_hotspot_detail``

Screening methodology is adapted from a price-action + strong-catalyst A-share workflow:
mechanical recall is treated as *candidate generation only*, never a trade signal.
"""
from __future__ import annotations

__version__ = "0.1.0"
# Integration contract version negotiated with the host adapter layer.
CONTRACT_VERSION = "1"

# Capability flags surfaced via get_status(); the host may branch on these.
CAPABILITIES = (
    "screen",
    "list_strategies",
    "hotspot",
    "daily_history",
    "llm_rank",
)

SUPPORTED_MARKETS = ("cn",)

__all__ = ["__version__", "CONTRACT_VERSION", "CAPABILITIES", "SUPPORTED_MARKETS"]
