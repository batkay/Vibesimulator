"""Reading numbers back out of text fields and spin boxes."""

from __future__ import annotations


def positive_float(text: str, fallback: float) -> float:
    try:
        value = float(text)
    except ValueError:
        return fallback
    if value <= 0:
        return fallback
    return value


def optional_float(text: str) -> float | None:
    """Blank or unreadable is None."""
    text = text.strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def blank_zero(value: float) -> float | None:
    """A spin box at 0 means the value is not set."""
    number = float(value)
    if number == 0:
        return None
    return number
