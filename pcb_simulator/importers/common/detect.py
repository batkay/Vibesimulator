"""Recognize an IPC-2581 file from its root tag or the start of its text."""

from __future__ import annotations


def is_ipc2581(text: str) -> bool:
    return "IPC2581" in text.upper().replace("-", "").replace("_", "")
