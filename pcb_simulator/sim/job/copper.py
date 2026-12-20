"""Foil thickness and conductivity on the job's copper. Every run is lossy copper."""

from __future__ import annotations

from ...board import Board
from ...board.defaults import DEFAULT_COPPER_THICKNESS_MM

_OZ_M = 35e-6


def tag_copper(board: Board, job: dict, conductivity: float) -> None:
    """Thickness is metres, the unit in the openEMS 35 µm example."""
    job["conductivity"] = float(conductivity)
    for item in job["metals"]:
        item["thickness_m"] = _thickness_m(board, float(item["z"]))


def _thickness_m(board: Board, z_mm: float) -> float:
    for layer in board.stackup:
        if layer.kind != "copper" or layer.z_mm is None:
            continue
        if abs(layer.z_mm - z_mm) < 1e-6:
            mm = layer.thickness_mm if layer.thickness_mm > 0 else DEFAULT_COPPER_THICKNESS_MM
            return mm * 1e-3
    return _OZ_M
