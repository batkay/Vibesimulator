"""The stackup used when a board file has no stackup block."""

from __future__ import annotations

from .board import StackLayer
from .defaults import (
    DEFAULT_BOARD_THICKNESS_MM,
    DEFAULT_COPPER_THICKNESS_MM,
    DEFAULT_DIELECTRIC_MATERIAL,
    DEFAULT_EPS_R,
    DEFAULT_LOSS_TANGENT,
)


def assumed_stackup(copper_names: list[str], thickness: float = DEFAULT_BOARD_THICKNESS_MM):
    """Alternate copper and dielectric layers when the file has no stackup block."""
    names = copper_names or ["top", "bottom"]
    layers: list[StackLayer] = []
    n_gaps = max(len(names) - 1, 1)
    diel = thickness / n_gaps
    for index, name in enumerate(names):
        layers.append(StackLayer(name=name, kind="copper", thickness_mm=DEFAULT_COPPER_THICKNESS_MM))
        if index != len(names) - 1:
            layers.append(
                StackLayer(
                    name=f"dielectric {index + 1}",
                    kind="dielectric",
                    thickness_mm=diel,
                    material=DEFAULT_DIELECTRIC_MATERIAL,
                    eps_r=DEFAULT_EPS_R,
                    loss_tangent=DEFAULT_LOSS_TANGENT,
                )
            )
    return layers
