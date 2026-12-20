"""In-memory board. The classes live in ``board.py``."""

from .board import (
    Board,
    CopperPoly,
    Layer,
    Pad,
    StackLayer,
    Via,
    assign_stackup_z,
    default_reference_net,
)
from .assumed import assumed_stackup
from .defaults import (
    DEFAULT_BOARD_THICKNESS_MM,
    DEFAULT_COPPER_THICKNESS_MM,
    DEFAULT_DIELECTRIC_MATERIAL,
    DEFAULT_EPS_R,
    DEFAULT_GND_NETS,
    DEFAULT_LOSS_TANGENT,
    GND_NET_PREFIX,
    assumed_stackup_import_warning,
    missing_dielectric_eps_warning,
)

__all__ = [
    "Board",
    "CopperPoly",
    "Layer",
    "Pad",
    "StackLayer",
    "Via",
    "assign_stackup_z",
    "default_reference_net",
    "DEFAULT_BOARD_THICKNESS_MM",
    "DEFAULT_COPPER_THICKNESS_MM",
    "DEFAULT_DIELECTRIC_MATERIAL",
    "DEFAULT_EPS_R",
    "DEFAULT_GND_NETS",
    "DEFAULT_LOSS_TANGENT",
    "GND_NET_PREFIX",
    "assumed_stackup",
    "assumed_stackup_import_warning",
    "missing_dielectric_eps_warning",
]
