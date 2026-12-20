"""Stop ``crossing``: cap the steps at one round trip of the longest trace."""

from __future__ import annotations

import math

# Courant number openEMS uses for the default timestep. Lines in the job are millimetres.
_CFL = 0.99
_C0 = 299_792_458.0


def _mesh_gaps_and_spans(job: dict) -> tuple[list[float], list[float]] | None:
    """Smallest gap and full span on each axis, in metres. None when an axis has no cell."""
    mesh = job.get("mesh") or {}
    gaps_m: list[float] = []
    spans_m: list[float] = []
    for key in ("x", "y", "z"):
        lines = sorted(float(value) for value in (mesh.get(key) or []))
        if len(lines) < 2:
            return None
        gaps = [b - a for a, b in zip(lines, lines[1:]) if b - a > 1e-12]
        if not gaps:
            return None
        gaps_m.append(min(gaps) * 1e-3)
        spans_m.append((lines[-1] - lines[0]) * 1e-3)
    return gaps_m, spans_m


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


def _f_max(job: dict) -> float:
    try:
        return float(job.get("f_max_hz") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def _distance(job: dict, spans_m: list[float]) -> tuple[float, str]:
    """Metres to travel, and ``trace`` or ``mesh``.

    A round trip is twice this distance. The trace length is the copper route.
    The mesh span is the whole box, which is longer than the route.
    """
    raw = job.get("route_mm")
    try:
        route_mm = float(raw) if raw is not None else 0.0
    except (TypeError, ValueError):
        route_mm = 0.0
    if route_mm > 0:
        return route_mm * 1e-3, "trace"
    return max(spans_m), "mesh"


def round_trip_s(job: dict) -> float | None:
    """Seconds out and back along ``route_mm``, or the longest mesh span, at ``c / sqrt(max eps_r)``."""
    measured = _mesh_gaps_and_spans(job)
    if measured is None:
        return None
    distance, _kind = _distance(job, measured[1])
    return 2.0 * distance / (_C0 / math.sqrt(_max_eps(job)))


def crossing_steps(job: dict) -> int | None:
    """Steps for one round trip, a short wait for the open, and the Gaussian pulse.

    The pulse length matches ``SetGaussExcite(0, f_max)``: ``ceil(9 / (pi * f_max) / dt)``.
    Travel is out and back along ``route_mm`` when the job has it, at
    ``c / sqrt(max eps_r)``, then 15% of that trip plus ``2/f_max`` so the end
    reflection can rise. With no route, the distance is the longest mesh span
    and that wait is omitted.
    ``dt`` is ``0.99 / (c * sqrt(1/dx^2 + 1/dy^2 + 1/dz^2))`` with the gaps in metres.
    Returns None when the mesh has no cell to measure.
    """
    measured = _mesh_gaps_and_spans(job)
    if measured is None:
        return None
    gaps_m, spans_m = measured
    dt = _CFL / (_C0 * math.sqrt(sum(1.0 / (gap * gap) for gap in gaps_m)))
    distance, kind = _distance(job, spans_m)
    travel = 2.0 * distance / (_C0 / math.sqrt(_max_eps(job)))
    fc = _f_max(job)
    pulse = 9.0 / (math.pi * fc) if fc > 0 else 0.0
    # A fraction of the trip covers a route measured a little short, and a wave
    # that is not exactly at the bulk dielectric speed. The edge term follows
    # f max, so a short trace does not inherit a fixed wait.
    settle = 0.0
    if kind == "trace":
        settle = 0.15 * travel + (2.0 / fc if fc > 0 else 0.0)
    return max(1, math.ceil((travel + pulse + settle) / dt))


def apply_stop(job: dict) -> dict:
    """Lower ``nr_ts`` in memory for a crossing stop. The job file stays as written.

    The typed cap still wins when it is the smaller number. Other stop modes
    leave the cap alone. Reaching the trace round trip is a finished run.
    Reaching the typed cap before that trip is not.
    """
    if str(job.get("stop") or "") != "crossing":
        return job
    try:
        cap = int(job.get("nr_ts") or 1_000_000)
    except (TypeError, ValueError):
        cap = 1_000_000
    cap = max(cap, 1)
    steps = crossing_steps(job)
    if steps is None:
        print(
            f"Step cap stays {cap:,}. The crossing length could not be estimated from this mesh.",
            flush=True,
        )
        return job
    reduced = max(1, min(cap, steps))
    _gaps, spans_m = _mesh_gaps_and_spans(job)
    _metres, kind = _distance(job, spans_m)
    if reduced < cap and kind == "trace":
        print(
            f"Step cap for this run is {reduced:,}. That is a trip to the end of the "
            f"longest trace ({float(job['route_mm']):.0f} mm) and back, plus a short wait for the open "
            f"at that end, plus the source pulse. "
            f"The typed cap is {cap:,}. The energy limit can stop earlier.",
            flush=True,
        )
    elif reduced < cap:
        print(
            f"Step cap for this run is {reduced:,}. That covers two crossings of the mesh "
            f"plus the source pulse. The typed cap is {cap:,}. The energy limit can stop earlier.",
            flush=True,
        )
    else:
        print(
            f"Step cap for this run is {cap:,}, the typed cap. "
            f"A round trip would be {steps:,} steps.",
            flush=True,
        )
    updated = {**job, "nr_ts": reduced}
    if kind == "trace" and reduced < cap:
        updated["stop_kind"] = "trace"
    return updated
