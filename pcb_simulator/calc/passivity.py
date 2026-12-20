"""Passivity of a solved network.

A board without sources dissipates power, so the Hermitian part of Z,
(Z + Z^H) / 2, has no negative eigenvalue. For one port that is Re Z11 >= 0.
A negative part comes from a field record cut off before it settled.

A lossless coil has Re Z near 0 and |Z| in the hundreds of ohms, so rounding
alone gives a small negative part. A frequency is counted only when the
negative part is more than ``PASSIVE_TOL`` of the largest |Z| entry there.
"""

from __future__ import annotations

import numpy as np

PASSIVE_TOL = 0.05


def negative_resistance(S: np.ndarray, z0: np.ndarray) -> np.ndarray:
    """Most negative eigenvalue of the Hermitian part of Z over its norm, per frequency.

    0 or above is passive. ``S`` is (freq, port, port), ``z0`` one value per port.
    """
    S = np.asarray(S, dtype=complex)
    if S.ndim != 3 or S.shape[0] == 0:
        return np.zeros(0)
    n = S.shape[1]
    ref = np.diag(np.sqrt(np.asarray(z0, dtype=float).reshape(-1)[:n]).astype(complex))
    eye = np.eye(n, dtype=complex)
    out = np.zeros(S.shape[0])
    for k, s in enumerate(S):
        try:
            z = ref @ (eye + s) @ np.linalg.inv(eye - s) @ ref
        except np.linalg.LinAlgError:
            continue
        scale = float(np.max(np.abs(z)))
        if not np.isfinite(scale) or scale <= 0:
            continue
        hermitian = (z + z.conj().T) / 2
        out[k] = min(float(np.linalg.eigvalsh(hermitian)[0]) / scale, 0.0)
    return out


def active_band(
    freq: np.ndarray, S: np.ndarray, z0: np.ndarray, tol: float = PASSIVE_TOL
) -> tuple[float, float] | None:
    """Lowest and highest frequency whose negative resistance passes ``tol``."""
    worst = negative_resistance(S, z0)
    bad = np.flatnonzero(worst < -tol)
    if bad.size == 0:
        return None
    freq = np.asarray(freq, dtype=float)
    return float(freq[bad[0]]), float(freq[bad[-1]])
