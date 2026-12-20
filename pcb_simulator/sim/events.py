"""The ``PCB_SIM`` progress line the window reads from the solver process."""

from __future__ import annotations

import json


def emit(payload: dict) -> None:
    print("PCB_SIM " + json.dumps(payload), flush=True)
