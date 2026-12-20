"""Stackup layers. A value in the file wins; a missing one gets the default from ``board/defaults.py``."""

from __future__ import annotations

from ...board import Board, StackLayer, assign_stackup_z
from ...board.assumed import assumed_stackup
from ...board.defaults import (
    DEFAULT_BOARD_THICKNESS_MM,
    DEFAULT_COPPER_THICKNESS_MM,
    DEFAULT_DIELECTRIC_MATERIAL,
    DEFAULT_EPS_R,
    DEFAULT_LOSS_TANGENT,
    assumed_stackup_import_warning,
    missing_dielectric_eps_warning,
)


def copper_layer(name: str, thickness_mm: float | None) -> StackLayer:
    thickness = thickness_mm if thickness_mm and thickness_mm > 0 else DEFAULT_COPPER_THICKNESS_MM
    return StackLayer(name=name, kind="copper", thickness_mm=thickness)


def dielectric_layer(
    name: str,
    thickness_mm: float,
    eps_r: float | None,
    loss_tangent: float | None,
    warnings: list[str],
    material: str | None = None,
) -> StackLayer:
    """A dielectric with thickness and no εr gets the default εr and a warning."""
    if thickness_mm > 0 and eps_r is None:
        eps_r = DEFAULT_EPS_R
        warnings.append(missing_dielectric_eps_warning(name))
    if thickness_mm > 0 and loss_tangent is None:
        loss_tangent = DEFAULT_LOSS_TANGENT
    return StackLayer(
        name=name,
        kind="dielectric",
        thickness_mm=thickness_mm,
        eps_r=eps_r,
        loss_tangent=loss_tangent,
        material=material or (DEFAULT_DIELECTRIC_MATERIAL if eps_r else None),
    )


def finish_stackup(board: Board, stackup: list[StackLayer], *, real: bool) -> None:
    """Install a stackup. `real` is False when every dielectric thickness was missing."""
    if real and any(layer.kind == "dielectric" and layer.thickness_mm > 0 for layer in stackup):
        board.stackup = stackup
        board.assumed_stackup = False
        board.thickness_mm = sum(
            layer.thickness_mm for layer in stackup if layer.kind == "dielectric" and layer.thickness_mm > 0
        )
    else:
        names = [layer.name for layer in stackup if layer.kind == "copper"]
        board.stackup = assumed_stackup(names)
        board.assumed_stackup = True
        board.thickness_mm = DEFAULT_BOARD_THICKNESS_MM
        board.warnings.append(assumed_stackup_import_warning())
    assign_stackup_z(board.stackup)
