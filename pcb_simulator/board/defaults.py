"""Material and stackup fallbacks when a board file omits data.

Importers, ``Board.top_eps``, PDN, and Djordjevic–Sarkar share these values.
"""

from __future__ import annotations

DEFAULT_EPS_R = 4.5
DEFAULT_LOSS_TANGENT = 0.02
DEFAULT_BOARD_THICKNESS_MM = 1.6
DEFAULT_COPPER_THICKNESS_MM = 0.035
DEFAULT_DIELECTRIC_MATERIAL = "FR4"

DEFAULT_GND_NETS = ("GND", "GNDA", "VSS", "AGND", "DGND")
GND_NET_PREFIX = "GND"


def assumed_stackup_import_warning(thickness_mm: float = DEFAULT_BOARD_THICKNESS_MM) -> str:
    copper_um = DEFAULT_COPPER_THICKNESS_MM * 1000
    return (
        f"No copper stackup in the file. Assuming {thickness_mm:g} mm FR-4 "
        f"(εr {DEFAULT_EPS_R}, tanδ {DEFAULT_LOSS_TANGENT}) and {copper_um:.0f} µm copper. "
        "Edit the stackup before trusting a result."
    )


def assumed_stackup_ui_note(thickness_mm: float = DEFAULT_BOARD_THICKNESS_MM) -> str:
    copper_um = DEFAULT_COPPER_THICKNESS_MM * 1000
    return (
        f"This board has no stackup. Assuming {thickness_mm:g} mm FR-4 "
        f"(εr {DEFAULT_EPS_R}, tanδ {DEFAULT_LOSS_TANGENT}) and {copper_um:.0f} µm copper. "
        "Edit the table if that is not the stack you want to simulate."
    )


def missing_dielectric_eps_warning(layer_name: str) -> str:
    return (
        f"{layer_name} has thickness but no dielectric constant. "
        f"Using εr {DEFAULT_EPS_R} and tanδ {DEFAULT_LOSS_TANGENT}."
    )