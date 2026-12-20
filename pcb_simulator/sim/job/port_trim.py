"""Shorten an in-plane port to the gap between its two copper ends."""

from __future__ import annotations

from dataclasses import replace

from shapely.geometry import Point
from shapely.ops import unary_union

from ...board import Board
from ...board.geom import as_polygon
from ...model.mesh import Mesh, PortBox

_EDGE_TOL_MM = 1e-3


def layer_copper(board: Board, cropped, port: PortBox):
    """Copper on the plane of an in-plane port, or None for a port between layers."""
    if port.exc_dir == "z" or abs(port.start[2] - port.stop[2]) > 1e-9:
        return None
    shapes = []
    for poly in cropped.copper:
        z = board.layer_z(poly.layer)
        if z is None or abs(z - port.start[2]) > 1e-6:
            continue
        geom = as_polygon(poly.points, poly.holes)
        if geom is not None and not geom.is_empty:
            shapes.append(geom)
    return unary_union(shapes) if shapes else None


def trim_to_gap(port: PortBox, mesh: Mesh, copper) -> tuple[PortBox, list[list[list[float]]]]:
    """Shorten an in-plane port to the mesh edges between its two copper ends.

    openEMS spreads the port resistance evenly along the sheet. Copper under
    part of the sheet shorts that part, so a sheet laid onto both pads acts as
    a fraction of its R. The run then terminates every other port in that
    fraction while the S matrix assumes R.

    openEMS tests an edge at its midpoint. A pad boundary often falls on that
    midpoint or on the sheet's own grid line, where the test can go either way.
    The resistor keeps only edges clearly off copper. The rest of the original
    sheet is returned as metal strips, so the trimmed ends land on copper.
    """
    axis = {"x": 0, "y": 1}.get(port.exc_dir)
    if copper is None or axis is None:
        return port, []
    other = 1 - axis
    along_lines = mesh.x if axis == 0 else mesh.y
    across_lines = mesh.y if axis == 0 else mesh.x
    lo, hi = sorted((port.start[axis], port.stop[axis]))
    a_lo, a_hi = sorted((port.start[other], port.stop[other]))
    nodes = [v for v in along_lines if lo - 1e-9 <= v <= hi + 1e-9]
    across = [v for v in across_lines if a_lo - 1e-9 <= v <= a_hi + 1e-9] or [(a_lo + a_hi) / 2]
    if len(nodes) < 3:
        return port, []
    inner = copper.buffer(-_EDGE_TOL_MM)
    outer = copper.buffer(_EDGE_TOL_MM)

    def at(mid: float, c: float) -> Point:
        return Point((mid, c) if axis == 0 else (c, mid))

    def clear_air(a: float, b: float) -> bool:
        mid = (a + b) / 2
        return not any(outer.covers(at(mid, c)) for c in across)

    def on_metal(a: float, b: float) -> bool:
        mid = (a + b) / 2
        return any(inner.covers(at(mid, c)) for c in across)

    air = [clear_air(a, b) for a, b in zip(nodes, nodes[1:])]
    best = None
    index = 0
    while index < len(air):
        if not air[index]:
            index += 1
            continue
        end = index
        while end < len(air) and air[end]:
            end += 1
        bounded = index > 0 and end < len(air)
        if bounded and (best is None or end - index > best[1] - best[0]):
            best = (index, end)
        index = end
    if best is None:
        return port, []
    if not (any(on_metal(a, b) for a, b in zip(nodes[: best[0] + 1], nodes[1 : best[0] + 1]))
            and any(on_metal(a, b) for a, b in zip(nodes[best[1] :], nodes[best[1] + 1 :]))):
        return port, []
    new_lo, new_hi = nodes[best[0]], nodes[best[1]]
    start, stop = list(port.start), list(port.stop)
    if port.start[axis] <= port.stop[axis]:
        start[axis], stop[axis] = new_lo, new_hi
    else:
        start[axis], stop[axis] = new_hi, new_lo

    def strip(u0: float, u1: float) -> list[list[float]]:
        if axis == 0:
            return [[u0, a_lo], [u1, a_lo], [u1, a_hi], [u0, a_hi]]
        return [[a_lo, u0], [a_hi, u0], [a_hi, u1], [a_lo, u1]]

    strips = [strip(nodes[0], new_lo), strip(new_hi, nodes[-1])]
    return replace(port, start=tuple(start), stop=tuple(stop)), strips
