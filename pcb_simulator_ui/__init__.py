"""Desktop UI for the PCB simulator. The engine package is pcb_simulator."""

from __future__ import annotations

import sys
from pathlib import Path

__version__ = "0.1.0"

_ENGINE = Path(__file__).resolve().parents[1] / "engine"
if _ENGINE.is_dir():
    path = str(_ENGINE)
    if path not in sys.path:
        sys.path.insert(0, path)
