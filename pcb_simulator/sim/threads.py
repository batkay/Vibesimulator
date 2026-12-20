"""Core count passed to ``fdtd.Run``."""

from __future__ import annotations

import os


def thread_count(value) -> int:
    """Cores for the FDTD loop.

    openEMS 0.37 treats numThreads 0 as "start at 1 and search upward". The
    operator setup then uses every core, and the timestep loop stays on one
    core until that search moves. Passing the machine's core count starts
    the loop on all of them.
    """
    try:
        count = int(value) if value else 0
    except (TypeError, ValueError):
        count = 0
    if count <= 0:
        count = os.cpu_count() or 1
    return max(count, 1)
