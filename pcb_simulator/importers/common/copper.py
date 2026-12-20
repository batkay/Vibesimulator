"""Copper polygons every importer builds the same way."""

from __future__ import annotations

from ...board import Board, CopperPoly
from ...board.geom import as_polygon, buffer_centerline, pad_polygon, polygon_parts


def trace_copper(
    centerline: list[tuple[float, float]],
    width: float,
    layer: str,
    net: str,
    source: str,
    cap: str = "round",
) -> CopperPoly | None:
    points = buffer_centerline(centerline, width, cap)
    if not points:
        return None
    return CopperPoly(points=points, layer=layer, net=net, kind="trace", feature_mm=width, source=source)


def add_zone(
    board: Board,
    outer: list[tuple[float, float]],
    holes: list[list[tuple[float, float]]],
    layer: str,
    net: str,
    source: str,
) -> bool:
    """Add a filled zone. An outline that cannot be repaired is a warning and adds no copper."""
    geom = as_polygon(outer, holes)
    if geom is None:
        board.warnings.append(f"Skipped an invalid zone fill on {layer} net {net}.")
        return False
    for points, inner in polygon_parts(geom):
        board.copper.append(CopperPoly(points=points, layer=layer, net=net, kind="zone", holes=inner, source=source))
    return True


def place_shape(
    kind: str,
    width: float,
    height: float,
    center: tuple[float, float],
    rotation: float,
    mirror: bool,
    radius: float = 0.0,
) -> tuple[list[tuple[float, float]], list, float] | None:
    """Circle, rect, roundrect, or oval pad. Returns points, holes, and the smaller side."""
    if width <= 0 or height <= 0:
        return None
    if kind == "circle":
        return pad_polygon("circle", (width, width), center, rotation, mirror), [], width
    if kind == "roundrect":
        ratio = max(0.0, min(0.5, radius / min(width, height)))
        points = pad_polygon("roundrect", (width, height), center, rotation, mirror, ratio)
    elif kind in {"rect", "oval"}:
        points = pad_polygon(kind, (width, height), center, rotation, mirror)
    else:
        return None
    return points, [], min(width, height)
