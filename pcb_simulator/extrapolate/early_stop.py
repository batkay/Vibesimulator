"""Stop an excitation once its tail is predictable, and extend its probe files.

Every ``POLL_S`` the watcher reads each port's voltage and current probe.
Past the source pulse it fits two windows: the last ``SHORT`` and the last
``LONG`` fraction of the tail. Each fit continues every probe to the noise
floor, and the S column follows as in ``CalcPort``. When the two columns
agree to ``AGREE_TOL`` (as a relative error on the driven port's input
impedance) at ``COVERAGE`` of the frequencies, on two polls in a row, the
watcher writes ``ABORT`` into the run folder. openEMS stops there gracefully.

``extend`` then writes the recorded samples plus the long-window continuation
into a ``tail`` folder beside the probes, under the same names, so
``CalcPort`` reads the extended record. The original files are not changed.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .tail_fit import continue_record, fit_tail

POLL_S = 15.0
SHORT = 0.5
LONG = 0.8
AGREE_TOL = 0.01
COVERAGE = 0.98
MIN_WINDOW = 40
TAIL_DIR = "tail"


@dataclass
class Agreement:
    worst: float
    coverage: float
    off_band: tuple[float, float] | None = None


@dataclass
class ProbeSet:
    """Voltage and current probe file names for every port, in port order."""

    voltage: list[str]
    current: list[str]


def read_probe(path: Path) -> tuple[np.ndarray, np.ndarray]:
    """Time and value columns. A half-written last line is skipped."""
    times, values = [], []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return np.zeros(0), np.zeros(0)
    for line in text.splitlines():
        if not line or line.lstrip().startswith("%"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        try:
            t, v = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        times.append(t)
        values.append(v)
    return np.asarray(times), np.asarray(values)


def pulse_end_s(f_max_hz: float) -> float:
    """End of ``SetGaussExcite(0, f_max)``: 9 / (pi f_max)."""
    return 9.0 / (math.pi * f_max_hz) if f_max_hz > 0 else 0.0


def _dft(t: np.ndarray, y: np.ndarray, freq: np.ndarray) -> np.ndarray:
    """Same transform as ``openEMS.utilities.DFT_time2freq`` for a pulse."""
    if t.size < 2:
        return np.zeros(freq.size, dtype=complex)
    dt = t[1] - t[0]
    return 2.0 * dt * (np.exp(-2j * np.pi * np.outer(freq, t)) @ y)


def _continued(t: np.ndarray, y: np.ndarray, start: int, model) -> tuple[np.ndarray, np.ndarray]:
    full = continue_record(y, start, model)
    dt = t[1] - t[0]
    extra = full.size - t.size
    times = np.concatenate([t, t[-1] + dt * np.arange(1, extra + 1)]) if extra > 0 else t
    return times, full


def _window_start(t: np.ndarray, after_s: float, fraction: float) -> int | None:
    tail = np.flatnonzero(t >= after_s)
    if tail.size < MIN_WINDOW:
        return None
    count = int(tail.size * fraction)
    if count < MIN_WINDOW:
        return None
    return int(t.size - count)


def _uniform(t: np.ndarray) -> bool:
    if t.size < 3:
        return False
    steps = np.diff(t)
    return bool(np.all(np.abs(steps - steps[0]) <= 1e-6 * abs(steps[0]) + 1e-18))


def predict(
    sim_path: Path,
    probes: ProbeSet,
    freq: np.ndarray,
    z0: np.ndarray,
    excite: int,
    after_s: float,
    fraction: float,
) -> tuple[np.ndarray, list[tuple[np.ndarray, np.ndarray]], list[tuple[np.ndarray, np.ndarray]]] | None:
    """S column from a fit on the last ``fraction`` of each tail, plus the continued records."""
    volts, amps = [], []
    for names, out in ((probes.voltage, volts), (probes.current, amps)):
        for name in names:
            t, y = read_probe(sim_path / name)
            if not _uniform(t):
                return None
            start = _window_start(t, after_s, fraction)
            if start is None:
                return None
            model = fit_tail(y[start:])
            if model is None:
                return None
            out.append(_continued(t, y, start, model))
    uf = [_dft(t, y, freq) for t, y in volts]
    jf = [_dft(t, y, freq) for t, y in amps]
    z0 = np.asarray(z0, dtype=float)
    inc = 0.5 * (uf[excite] + jf[excite] * z0[excite])
    column = np.zeros((freq.size, len(uf)), dtype=complex)
    with np.errstate(divide="ignore", invalid="ignore"):
        for i in range(len(uf)):
            ref = uf[i] - 0.5 * (uf[i] + jf[i] * z0[i])
            column[:, i] = ref / inc
    return column, volts, amps


def agreement(short: np.ndarray, long: np.ndarray, excite: int, freq: np.ndarray) -> Agreement:
    """Relative input-impedance error implied by the difference of two S columns.

    dZ/Z = 2 dS / (1 - S^2) for the driven port. The other entries use the
    same scale, so a through path is held to the same tolerance.
    """
    s = long[:, excite]
    scale = np.maximum(np.abs(1.0 - s * s), 1e-6)
    diff = np.linalg.norm(short - long, axis=1)
    rel = 2.0 * diff / scale
    rel = np.where(np.isfinite(rel), rel, np.inf)
    good = rel <= AGREE_TOL
    off = np.flatnonzero(~good)
    band = (float(freq[off[0]]), float(freq[off[-1]])) if off.size else None
    return Agreement(float(np.max(rel)) if rel.size else math.inf, float(np.mean(good)) if good.size else 0.0, band)


@dataclass
class TailWatch:
    sim_path: Path
    probes: ProbeSet
    freq: np.ndarray
    z0: np.ndarray
    excite: int
    f_max_hz: float
    log: object = print
    poll_s: float = POLL_S
    result: Agreement | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def check(self) -> Agreement | None:
        after = pulse_end_s(self.f_max_hz)
        short = predict(self.sim_path, self.probes, self.freq, self.z0, self.excite, after, SHORT)
        long = predict(self.sim_path, self.probes, self.freq, self.z0, self.excite, after, LONG)
        if short is None or long is None:
            return None
        return agreement(short[0], long[0], self.excite, self.freq)

    def _run(self) -> None:
        streak = 0
        while not self._stop.wait(self.poll_s):
            try:
                found = self.check()
            except Exception:  # noqa: BLE001 - a half-written probe must not end the run
                found = None
            if found is None or found.coverage < COVERAGE:
                streak = 0
                continue
            streak += 1
            if streak < 2:
                continue
            self.result = found
            (self.sim_path / "ABORT").write_text("tail fit agreed\n", encoding="utf-8")
            self.log(describe(found))
            return


def describe(found: Agreement) -> str:
    text = (
        f"Stopped early: two fits of the decaying tail agree within {AGREE_TOL:.0%} on the input impedance "
        f"at {found.coverage:.0%} of the frequencies."
    )
    if found.off_band is not None:
        lo, hi = found.off_band
        text += (
            f" Outside that, between {lo / 1e6:.4g} and {hi / 1e6:.4g} MHz, "
            f"they differ by up to {found.worst:.0%}."
        )
    return text


def extend(sim_path: Path, probes: ProbeSet, f_max_hz: float) -> Path | None:
    """Write the extended probes into ``sim_path / TAIL_DIR``. None when the fit fails."""
    after = pulse_end_s(f_max_hz)
    out = sim_path / TAIL_DIR
    out.mkdir(exist_ok=True)
    for name in [*probes.voltage, *probes.current]:
        t, y = read_probe(sim_path / name)
        if not _uniform(t):
            return None
        start = _window_start(t, after, LONG)
        if start is None:
            return None
        model = fit_tail(y[start:])
        if model is None:
            return None
        times, values = _continued(t, y, start, model)
        lines = ["% extended by pcb_simulator tail fit", "% t/s\tvalue"]
        lines.extend(f"{a:.12e}\t{b:.12e}" for a, b in zip(times, values))
        (out / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
