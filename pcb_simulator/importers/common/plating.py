"""Whether a drill or hole is unplated, from an attribute name or value."""

from __future__ import annotations

_UNPLATED = ("nplt", "unplat", "nonplat", "npth")


def is_unplated(text: str) -> bool:
    compact = text.strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    return compact in {"non", "np"} or any(token in compact for token in _UNPLATED)
