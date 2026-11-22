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


def assumed_stackup(copper_names: list[str], thickness: float = DEFAULT_BOARD_THICKNESS_MM):
    """Alternate copper and dielectric layers when the file has no stackup block."""
    from .board import StackLayer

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