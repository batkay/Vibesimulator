"""How long a wave takes out and back along the longest port route.

``damping.py`` caps its damping by this round trip, so a wave that arrives one
trip late is scaled by at most a few percent.
"""

from __future__ import annotations

import math

_C0 = 299_792_458.0


def _spans_m(job: dict) -> list[float] | None:
    """Full span on each axis, in metres. None when an axis has no cell."""
    mesh = job.get("mesh") or {}
    spans = []
    for key in ("x", "y", "z"):
        lines = sorted(float(value) for value in (mesh.get(key) or []))
        if len(lines) < 2 or lines[-1] - lines[0] <= 1e-12:
            return None
        spans.append((lines[-1] - lines[0]) * 1e-3)
    return spans


def _max_eps(job: dict) -> float:
    eps = 1.0
    for mat in job.get("materials") or []:
        if not isinstance(mat, dict):
            continue
        for key in ("eps_r", "eps_inf"):
            try:
                value = float(mat.get(key))
            except (TypeError, ValueError):
                continue
            eps = max(eps, value)
    return eps


def round_trip_s(job: dict) -> float | None:
    """Seconds out and back along ``route_mm``, or the longest mesh span, at ``c / sqrt(max eps_r)``."""
    spans = _spans_m(job)
    if spans is None:
        return None
    try:
        route_mm = float(job.get("route_mm") or 0.0)
    except (TypeError, ValueError):
        route_mm = 0.0
    distance = route_mm * 1e-3 if route_mm > 0 else max(spans)
    return 2.0 * distance / (_C0 / math.sqrt(_max_eps(job)))
