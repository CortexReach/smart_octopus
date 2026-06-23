"""Strategy registry — importing this package registers all built-in strategies."""
from __future__ import annotations

from .base import Strategy, register, get_strategy, all_strategies

# Importing each module triggers its register(...) call.
from . import anomaly_pullback  # noqa: F401,E402  (price-action)

# P2/P3 strategies register on import; guard so a partial build still loads.
try:  # pragma: no cover - optional during phased build
    from . import terminal_reversal  # noqa: F401,E402
except Exception:  # noqa: BLE001
    pass
try:  # pragma: no cover
    from . import limit_up_ladder  # noqa: F401,E402
except Exception:  # noqa: BLE001
    pass
try:  # pragma: no cover
    from . import catalyst_event  # noqa: F401,E402
except Exception:  # noqa: BLE001
    pass

__all__ = ["Strategy", "register", "get_strategy", "all_strategies"]
