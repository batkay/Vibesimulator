"""Whether the installed openEMS binary timesteps a Debye material.

The Debye timestep extension prints ``_DEBYE_MARK``. v0.37.0-rc1 has the
property and not the extension. Its Lorentz updater then reads a pole strength
as a plasma frequency and a relaxation time as a resonant frequency.
On Windows the name is inside openEMS.dll. The .pyd is only the Python
wrapper, and the v0.37.0 wheel does not contain the string.
"""

from __future__ import annotations

import os
from pathlib import Path

_DEBYE_MARK = "Debye Dispersive Material Extension"
_ready: bool | None = None


def engine_supports_debye(blob: bytes) -> bool:
    """True when ``blob`` is an openEMS binary that timesteps a Debye material."""
    mark = _DEBYE_MARK.encode("utf-8")
    return mark in blob or _DEBYE_MARK.encode("utf-16le") in blob


def engine_files() -> list[Path]:
    """Python wrapper plus the DLL CSXCAD loads for the timestep updater."""
    import openEMS

    root = Path(openEMS.__file__).resolve().parent
    paths = [root / "__init__.py", *sorted(root.glob("openEMS*.pyd"))]
    for key in ("OPENEMS_INSTALL_PATH", "CSXCAD_INSTALL_PATH"):
        base = os.environ.get(key)
        if base:
            paths.append(Path(base) / "openEMS.dll")
    return paths


def openems_supports_debye() -> bool:
    global _ready
    if _ready is None:
        blob = bytearray()
        for path in engine_files():
            if path.is_file():
                blob.extend(path.read_bytes())
        _ready = engine_supports_debye(bytes(blob))
    return _ready
