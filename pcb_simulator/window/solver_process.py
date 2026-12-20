"""The solver interpreter: QSettings, its environment, and its exit codes."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QProcessEnvironment, QSettings

import pcb_simulator


def _settings() -> QSettings:
    return QSettings("pcb-simulator", "pcb-simulator")


def solver_exit_message(exit_code: int) -> str:
    """Explain a native solver abort. -1073740791 is Windows 0xC0000409."""
    code = exit_code & 0xFFFFFFFF
    if code == 0xC0000409:
        return (
            "openEMS aborted while building the FDTD operator "
            f"(Windows 0xC0000409, exit {exit_code}). "
            "The log stops at \"Multithreaded operator using N threads\" because the next step "
            "allocates the operator for the whole mesh. On a large mesh that process usually runs out of memory. "
            "Crop a smaller region or move Copper mesh to Coarse. "
            "The S-parameter f max does not change the cell count. "
            "Threads set to 1 checks whether the multi-thread operator setup is the part that dies."
        )
    if exit_code < 0 or code >= 0xC0000000:
        return (
            f"openEMS crashed with Windows code {exit_code} (0x{code:08X}). "
            "The solver process died inside the native library."
        )
    return f"Solver exited with code {exit_code}."


def _guess_python() -> str:
    return sys.executable


def _child_env() -> QProcessEnvironment:
    """PYTHONPATH starts at the folder that holds the ``pcb_simulator`` package."""
    env = QProcessEnvironment.systemEnvironment()
    root = str(Path(pcb_simulator.__file__).resolve().parents[1])
    previous = env.value("PYTHONPATH")
    env.insert("PYTHONPATH", root if not previous else root + os.pathsep + previous)
    return env
