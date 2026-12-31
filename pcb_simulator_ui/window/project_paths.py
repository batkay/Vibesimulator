"""Where a project file and the ``.sim`` runs live."""

from __future__ import annotations

import shutil

from pathlib import Path


def project_file_for(board: Path) -> Path:
    """Project file sits beside the board. An ODB++ folder uses the folder name, not a file inside it."""
    name = board.name
    lower = name.lower()
    if board.is_dir():
        return board.with_name(name + ".pcbsim.json")
    for suffix in (".kicad_pcb", ".tar.gz", ".ipc2581"):
        if lower.endswith(suffix):
            return board.with_name(name[: -len(suffix)] + ".pcbsim.json")
    return board.with_name(board.stem + ".pcbsim.json")


def promote_run(staging: Path) -> Path:
    """Replace ``.sim/current`` with a finished run from ``.sim/next``.

    A run writes into ``next``, so Cancel, a failure, or closing the window leaves
    the previous ``current`` and its ``results.npz`` in place.
    """
    current = staging.parent / "current"
    if current.exists():
        shutil.rmtree(current)
    staging.rename(current)
    return current
