"""The Gaussian source of an S-parameter run.

``SetGaussExcite(0, f)`` lasts ``9 / (pi f)``. S is the reflected wave over the
incident one at each frequency, so the source shape cancels out of every
result as long as it has energy up to f max. A source wider than f max is
shorter, so the run reaches its tail sooner. It stays at or below the
frequency the open-space mesh is sized for, so every frequency it carries is
resolved. At the default f max of 5 GHz it equals f max.
"""

from __future__ import annotations

import math

SOURCE_FACTOR = 5.0


def source_hz_for(f_max_hz: float, mesh_f_hz: float) -> float:
    f_max = float(f_max_hz)
    return max(f_max, min(SOURCE_FACTOR * f_max, float(mesh_f_hz)))


def source_hz(job: dict) -> float:
    """The job's source bandwidth. An older job without ``source_hz`` used f max."""
    return float(job.get("source_hz") or job["f_max_hz"])


def pulse_s(job: dict) -> float:
    return 9.0 / (math.pi * source_hz(job))
