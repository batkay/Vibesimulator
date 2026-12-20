"""Elapsed-time lines while openEMS builds its operator.

openEMS walks every cell with no progress line of its own. The run-stats file
appears when the timestep loop starts, which ends this watch.
"""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .events import emit


def _watch(stop: threading.Event, fields: dict, started: float, sim_path: Path) -> None:
    stats = sim_path / "openEMS_run_stats.txt"
    while not stop.wait(10):
        if stats.is_file():
            return
        emit({"event": "operator", "elapsed_s": int(time.perf_counter() - started), **fields})


@contextmanager
def operator_watch(fields: dict, sim_path: Path):
    emit({"event": "operator", "elapsed_s": 0, **fields})
    stop = threading.Event()
    thread = threading.Thread(
        target=_watch,
        args=(stop, fields, time.perf_counter(), sim_path),
        daemon=True,
    )
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=1)
