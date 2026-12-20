"""Fit a uniformly sampled free decay as damped exponentials, and continue it.

Matrix pencil: the tail ``y[n] = Re(sum a_k z_k**n)`` makes a Hankel matrix of
low rank. Its leading singular vectors give the poles ``z_k`` as eigenvalues,
and least squares gives the amplitudes. A pole on or outside the unit circle
would never decay, so it is dropped and the amplitudes are fitted again.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

MAX_ORDER = 24
# Singular values below this fraction of the largest are noise.
RANK_TOL = 1e-7
# Continue until the predicted tail is this far below the record's peak.
UNTIL_REL = 1e-7
MAX_EXTRA = 400_000


@dataclass
class TailModel:
    poles: np.ndarray
    amps: np.ndarray

    def predict(self, start: int, count: int) -> np.ndarray:
        """Samples ``start`` … ``start + count - 1``, counted from the window's first sample."""
        if count <= 0 or self.poles.size == 0:
            return np.zeros(max(count, 0))
        n = np.arange(start, start + count, dtype=float)
        logs = np.log(self.poles.astype(complex))
        return np.real(np.exp(np.outer(n, logs)) @ self.amps)

    def slowest(self) -> float:
        """Largest pole magnitude, below 1 for a decaying model."""
        return float(np.max(np.abs(self.poles))) if self.poles.size else 0.0

    def slowest_samples(self, at: int, share: float = 0.01) -> float:
        """1/e decay, in samples, of the slowest pole that still carries ``share`` of the envelope at ``at``."""
        if self.poles.size == 0:
            return 0.0
        mags = np.abs(self.poles)
        parts = np.abs(self.amps) * mags**at
        total = float(np.sum(parts))
        if total <= 0:
            return 0.0
        live = mags[parts >= share * total]
        r = float(np.max(live)) if live.size else 0.0
        return -1.0 / math.log(r) if 0 < r < 1 else 0.0


def fit_tail(values: np.ndarray, max_order: int = MAX_ORDER, stride: int = 1) -> TailModel | None:
    """Fit every ``stride``-th sample. The model still counts in the original samples.

    ``stride`` must keep the decimated rate above twice the highest frequency in
    the tail, or a pole folds onto a wrong frequency.
    """
    stride = max(1, int(stride))
    if stride > 1:
        model = fit_tail(np.asarray(values, dtype=float)[::stride], max_order)
        if model is None or model.poles.size == 0:
            return model
        return TailModel(np.exp(np.log(model.poles.astype(complex)) / stride), model.amps)
    y = np.asarray(values, dtype=float)
    n = y.size
    if n < 8 or not np.all(np.isfinite(y)):
        return None
    if float(np.max(np.abs(y))) == 0.0:
        return TailModel(np.zeros(0, dtype=complex), np.zeros(0, dtype=complex))
    pencil = n // 2
    rows = n - pencil
    hankel = np.lib.stride_tricks.sliding_window_view(y, pencil + 1)[:rows]
    try:
        _u, sv, vh = np.linalg.svd(hankel, full_matrices=False)
    except np.linalg.LinAlgError:
        return None
    order = int(np.sum(sv > RANK_TOL * sv[0]))
    order = max(1, min(order, max_order, rows - 1, pencil))
    v = vh[:order].conj().T
    try:
        poles = np.linalg.eigvals(np.linalg.pinv(v[:-1]) @ v[1:])
    except np.linalg.LinAlgError:
        return None
    poles = poles[np.isfinite(poles) & (np.abs(poles) < 1.0 - 1e-12) & (np.abs(poles) > 1e-12)]
    if poles.size == 0:
        return None
    vander = np.power.outer(poles, np.arange(n)).T
    amps, *_ = np.linalg.lstsq(vander, y.astype(complex), rcond=None)
    return TailModel(poles, amps)


def extra_samples(model: TailModel, at: int, peak: float) -> int:
    """Samples past window index ``at`` until the envelope is ``UNTIL_REL`` of ``peak``."""
    r = model.slowest()
    if r <= 0 or peak <= 0:
        return 0
    envelope = float(np.sum(np.abs(model.amps) * np.abs(model.poles) ** at))
    target = UNTIL_REL * peak
    if envelope <= target:
        return 0
    count = math.ceil(math.log(target / envelope) / math.log(r))
    return int(min(max(count, 0), MAX_EXTRA))


def continue_record(values: np.ndarray, window_start: int, model: TailModel) -> np.ndarray:
    """The recorded samples followed by the model's continuation past the last one."""
    y = np.asarray(values, dtype=float)
    n_window = y.size - window_start
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    count = extra_samples(model, n_window, peak)
    return np.concatenate([y, model.predict(n_window, count)])
