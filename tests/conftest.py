"""Put the engine submodule on sys.path before UI tests import pcb_simulator."""

from __future__ import annotations

import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "engine"
if ENGINE.is_dir():
    path = str(ENGINE)
    if path not in sys.path:
        sys.path.insert(0, path)
