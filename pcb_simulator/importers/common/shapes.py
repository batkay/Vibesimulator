"""Ring and geometry cleanup for importers that build shapes from raw coordinates."""

from __future__ import annotations

from shapely.geometry.base import BaseGeometry


def open_ring(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Drop a repeated closing point."""
    if len(points) >= 2 and abs(points[0][0] - points[-1][0]) < 1e-9 and abs(points[0][1] - points[-1][1]) < 1e-9:
        return points[:-1]
    return points


def clean_geometry(geom: BaseGeometry | None) -> BaseGeometry | None:
    """Repair an invalid shape. An empty result is None."""
    if geom is None or geom.is_empty:
        return None
    if not geom.is_valid:
        geom = geom.buffer(0)
    if geom.is_empty:
        return None
    return geom
