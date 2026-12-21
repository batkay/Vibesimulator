"""Keep the spectrum of an excitation that did not settle finite.

A record cut while the board still rings makes the transform blow up at that
ring, and leaks ripples around it. Here frequency ``f`` is computed from
``u(t) exp(-sigma_f t)`` and ``i(t) exp(-sigma_f t)``, which is the response at
``s = sigma_f + j 2 pi f`` instead of on the frequency axis. A passive board is
still passive there, so Re Z stays at or above 0 and the peaks stay finite.

``sigma_f`` is the smallest of three numbers:

- what brings the end of the record down to ``RESIDUAL`` of its peak;
- ``FRACTION * 2 pi f``, so a reactance moves by about ``FRACTION`` and a
  resonance shows at most Q ``1 / (2 FRACTION)``;
- ``FRACTION`` divided by the round trip, so a wave one trip late is scaled by
  at most ``1 - FRACTION``.

The TDR keeps the undamped column. A record too short for the first number to
win is still cut, and ``describe`` says below which frequency.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ...extrapolate.early_stop import ProbeSet, read_probe

RESIDUAL = 1e-2
FRACTION = 0.02
END = 0.05


@dataclass
class Damped:
    column: np.ndarray
    sigma: np.ndarray
    needed: float
    left: float


def _records(sim_path: Path, names: list[str]) -> list[tuple[np.ndarray, np.ndarray]] | None:
    out = []
    for name in names:
        t, y = read_probe(Path(sim_path) / name)
        if t.size < 3:
            return None
        out.append((t, y))
    return out


def left_at_end(records: list[tuple[np.ndarray, np.ndarray]]) -> float:
    """Largest ratio, over every probe, of the last ``END`` of the record to its peak."""
    worst = 0.0
    for _t, y in records:
        peak = float(np.max(np.abs(y))) if y.size else 0.0
        if peak <= 0:
            continue
        tail = y[-max(1, int(y.size * END)):]
        worst = max(worst, float(np.max(np.abs(tail))) / peak)
    return worst


def sigmas(freq: np.ndarray, needed: float, trip_s: float | None) -> np.ndarray:
    sigma = np.minimum(needed, FRACTION * 2.0 * np.pi * np.asarray(freq, dtype=float))
    if trip_s is not None and trip_s > 0:
        sigma = np.minimum(sigma, FRACTION / trip_s)
    return np.maximum(sigma, 0.0)


def _dft(t: np.ndarray, y: np.ndarray, freq: np.ndarray, sigma: np.ndarray) -> np.ndarray:
    dt = t[1] - t[0]
    kernel = np.exp(-np.outer(sigma, t) - 2j * np.pi * np.outer(freq, t))
    return 2.0 * dt * (kernel @ y)


def damp(
    sim_path: Path,
    probes: ProbeSet,
    freq: np.ndarray,
    z0: np.ndarray,
    excite: int,
    trip_s: float | None,
) -> Damped | None:
    """The damped S column, or None when the record is already quiet or unreadable."""
    volts = _records(sim_path, probes.voltage)
    amps = _records(sim_path, probes.current)
    if volts is None or amps is None:
        return None
    left = left_at_end(volts + amps)
    if left <= RESIDUAL:
        return None
    span = max(float(t[-1] - t[0]) for t, _y in volts + amps)
    if span <= 0:
        return None
    freq = np.asarray(freq, dtype=float)
    needed = math.log(left / RESIDUAL) / span
    sigma = sigmas(freq, needed, trip_s)
    uf = [_dft(t, y, freq, sigma) for t, y in volts]
    jf = [_dft(t, y, freq, sigma) for t, y in amps]
    z0 = np.asarray(z0, dtype=float)
    inc = 0.5 * (uf[excite] + jf[excite] * z0[excite])
    column = np.zeros((freq.size, len(uf)), dtype=complex)
    with np.errstate(divide="ignore", invalid="ignore"):
        for i in range(len(uf)):
            column[:, i] = (uf[i] - 0.5 * (uf[i] + jf[i] * z0[i])) / inc
    return Damped(column, sigma, needed, left)


def describe(name: str, found: Damped, freq: np.ndarray) -> str:
    text = (
        f"{name} did not settle: the end of its record is still at {found.left:.1%} of the peak. "
        f"Its S parameters are computed with extra damping so the curves stay finite and passive. "
        f"A resonance shows at most Q {1 / (2 * FRACTION):.0f}, and elsewhere values move by about {FRACTION:.0%}. "
        "The TDR is not damped."
    )
    short = np.flatnonzero(found.sigma < found.needed * (1 - 1e-9))
    if short.size == found.sigma.size:
        text += (
            " The record is too short for that damping to hide the cut at any frequency, "
            "so the curves can still swing. A longer record is needed before the result can be trusted."
        )
    elif short.size:
        top = float(np.asarray(freq)[short[-1]])
        text += (
            f" Below {top / 1e6:.4g} MHz the record is too short for the damping to hide the cut fully, "
            "so ripples there are smaller but not gone."
        )
    return text
