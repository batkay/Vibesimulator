"""Where the PDN loads, VRM, and parts land: ports, RLC elements, or a short."""

from __future__ import annotations

from dataclasses import replace

from ...board import Board
from ...model.mesh import PortBox
from ...model.ports import port_between

# Port reference for the PDN field run. It is not a load on the board.
PDN_PORT_OHM = 0.1


def _return_layer(board: Board, layer: str) -> str:
    names = board.copper_names_top_to_bottom()
    if not names:
        return layer
    if layer and layer in names and len(names) > 1:
        return names[-1] if names[0] == layer else names[0]
    return names[-1]


def _ends(term, board: Board) -> tuple[tuple[float, float, str], tuple[float, float, str]]:
    layer = term.layer or _return_layer(board, "")
    ground = term.g_layer or _return_layer(board, layer)
    gx = term.x if term.gx is None else term.gx
    gy = term.y if term.gy is None else term.gy
    return (float(term.x), float(term.y), layer), (float(gx), float(gy), ground)


def _part_ends(part) -> tuple[tuple[float, float, str], tuple[float, float, str]] | None:
    if not part.layer_a or not part.layer_b:
        return None
    return (
        (float(part.ax), float(part.ay), part.layer_a),
        (float(part.bx), float(part.by), part.layer_b),
    )


def pdn_excitation(board, power_net, reference_net, vrm, loads, parts):
    """Load ports, plus lumped parts, the VRM short, and inductor ports."""
    warnings: list[str] = []
    ports: list[PortBox] = []
    extras: list[dict] = []
    stamps: list[dict] = []
    existing: list[PortBox] = []

    def place(name, ends):
        box = port_between(board, ends[0], ends[1], reference_net, existing, r_ohm=PDN_PORT_OHM, signal_net=power_net)
        if box is None:
            warnings.append(f"{name} has no copper span between its clicks.")
            return None
        box = replace(box, name=name)
        existing.append(box)
        return box

    for load in loads:
        box = place(load.name, _ends(load, board))
        if box is not None:
            ports.append(box)
    vrm_box = place("VRM", _ends(vrm, board))
    if vrm_box is not None:
        _place_vrm(vrm, vrm_box, ports, extras, stamps)
    for part in parts:
        ends = _part_ends(part)
        if ends is None:
            warnings.append(f"{part.name} needs a layer on each pad.")
            continue
        box = place(part.name, ends)
        if box is None:
            continue
        _place_part(part, box, ports, extras, stamps)
    return ports, extras, stamps, warnings


def _place_vrm(vrm, box: PortBox, ports, extras, stamps) -> None:
    resistance = abs(float(vrm.r_ohm))
    inductance = abs(float(vrm.l_nh)) * 1e-9
    if resistance < 1e-15 and inductance < 1e-15:
        extras.append({"kind": "short", "box": box})
        return
    if inductance > 0 and resistance < 1e-15:
        ports.append(box)
        stamps.append({"name": box.name, "r_ohm": 0.0, "l_h": inductance})
        return
    values = {}
    if resistance > 0:
        values["r_ohm"] = resistance
    if inductance > 0:
        values["l_h"] = inductance
    extras.append({"kind": "element", "box": box, "values": values})


def _place_part(part, box: PortBox, ports, extras, stamps) -> None:
    resistance = float(part.r_ohm or 0.0)
    inductance = float(part.l_nh or 0.0) * 1e-9
    capacitance = float(part.c_nf or 0.0) * 1e-9
    if inductance > 0 and capacitance <= 0:
        ports.append(box)
        stamps.append({"name": box.name, "r_ohm": resistance, "l_h": inductance})
        return
    values = {}
    if resistance > 0:
        values["r_ohm"] = resistance
    if inductance > 0:
        values["l_h"] = inductance
    if capacitance > 0:
        values["c_f"] = capacitance
    if not values:
        return
    extras.append({"kind": "element", "box": box, "values": values})
