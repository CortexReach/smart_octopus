"""A-share symbol helpers — canonical form is ``<6-digit>.<SH|SZ|BJ>``."""
from __future__ import annotations

from typing import Optional, Tuple


def split_symbol(symbol: str) -> Tuple[str, str]:
    """``'600519.SH'`` -> ``('600519', 'SH')``; bare code -> inferred exchange."""
    s = str(symbol or "").strip().upper()
    if "." in s:
        code, exch = s.rsplit(".", 1)
        return code.zfill(6), exch
    return s.zfill(6), infer_exchange(s)


def infer_exchange(code6: str) -> str:
    """Infer exchange from a 6-digit code (best-effort, A-share conventions)."""
    c = str(code6 or "").zfill(6)
    # NB: SH B-shares are 900xxx — match "90", not "9", so BSE 92xxxx falls through to the BJ check.
    if c.startswith(("60", "68", "90", "5", "11", "113", "118")):  # SH main/STAR/B/ETF/conv-bond
        return "SH"
    if c.startswith(("8", "43", "87", "92")):  # Beijing Stock Exchange / NEEQ-select
        return "BJ"
    return "SZ"  # 000/001/002/003 main, 300/301 ChiNext, 12x conv-bond


def canonical(symbol: str) -> str:
    """Return canonical ``<code>.<EXCH>`` form."""
    code, exch = split_symbol(symbol)
    return f"{code}.{exch}" if exch else code


def code6(symbol: str) -> str:
    """Return the bare 6-digit code (akshare style)."""
    return split_symbol(symbol)[0]


def is_a_share(symbol: str) -> bool:
    """True for ordinary A-share equities (excludes funds/bonds/indices)."""
    c, exch = split_symbol(symbol)
    if exch == "SH":
        return c.startswith(("60", "68"))
    if exch == "SZ":
        return c.startswith(("000", "001", "002", "003", "300", "301"))
    if exch == "BJ":
        return c.startswith(("8", "43", "87", "92"))
    return False


def is_st_name(name: Optional[str]) -> bool:
    """True if the stock name marks it as ST / *ST / delisting risk."""
    n = str(name or "").upper().replace(" ", "")
    return "ST" in n or "退" in n
