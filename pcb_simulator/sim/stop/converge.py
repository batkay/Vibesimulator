"""Stop ``converged``: end an excitation once its S column has stopped changing.

Every ``POLL_S`` the watcher reads every port's voltage and current probe and
transforms the record twice: up to now, and up to ``SEGMENT`` of the
post-pulse record earlier. The difference is how much the last stretch moved
each S entry. How much more is to come follows from how fast the port signals
are shrinking: the envelope over that stretch against the stretch before it
gives a ratio ``r``, and later stretches add at most ``r / (1 - r)`` of the
last change (a geometric series). Never less than the last change itself.

An entry counts as settled when that remaining change is within ``TOL`` of
``max(|S|, FLOOR)``. The driven port's reflection is also held to ``TOL`` on
the input impedance, ``dZ / Z = 2 dS / |1 - S^2|``, so a coil whose S11 sits
near -1 is not called settled while its Z still moves. Every frequency has to
settle, on two polls in a row. Then the watcher writes ``ABORT`` and openEMS
stops gracefully. Z, Smith, the differential curves and the TDR are all
computed from S, so they have settled with it.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ...extrapolate.early_stop import ProbeSet, pulse_end_s, read_probe
from ..source import source_hz

POLL_S = 15.0
TOL = 0.01
# Below -40 dB an S entry is held to this absolute change instead.
FLOOR = 0.01
# Smallest absolute change the impedance rule asks for (-80 dB).
Z_FLOOR = 1e-4
SEGMENT = 0.2
MIN_SAMPLES = 4
# A probe envelope below this fraction of its peak is numerical noise.
QUIET = 1e-6
# Energy ratio openEMS stops at on its own during an S-parameter run. A field
# this small has settled at every port, so the convergence check ends a run first.
ENERGY_FLOOR = 1e-8
REPORT_S = 120.0


@dataclass
class Settling:
    worst: float
    moving: float
    band: tuple[float, float] | None
    ratio: float
    end_s: float

    @property
    def settled(self) -> bool:
        return self.worst <= 1.0


def _uniform(t: np.ndarray) -> bool:
    if t.size < 3:
        return False
    steps = np.diff(t)
    return bool(np.all(np.abs(steps - steps[0]) <= 1e-6 * abs(steps[0]) + 1e-18))


def _dft_two(t: np.ndarray, y: np.ndarray, freq: np.ndarray, split: int) -> tuple[np.ndarray, np.ndarray]:
    """``DFT_time2freq`` of the first ``split`` samples and of all of them, in chunks."""
    dt = t[1] - t[0]
    head = np.zeros(freq.size, dtype=complex)
    total = np.zeros(freq.size, dtype=complex)
    chunk = 4096
    for lo in range(0, t.size, chunk):
        hi = min(lo + chunk, t.size)
        part = np.exp(-2j * np.pi * np.outer(freq, t[lo:hi])) * y[lo:hi]
        if hi <= split:
            head += part.sum(axis=1)
        elif lo < split:
            head += part[:, : split - lo].sum(axis=1)
        total += part.sum(axis=1)
    return 2.0 * dt * head, 2.0 * dt * total


def _column(uf: list[np.ndarray], jf: list[np.ndarray], z0: np.ndarray, excite: int) -> np.ndarray:
    inc = 0.5 * (uf[excite] + jf[excite] * z0[excite])
    column = np.zeros((inc.size, len(uf)), dtype=complex)
    with np.errstate(divide="ignore", invalid="ignore"):
        for i in range(len(uf)):
            column[:, i] = (uf[i] - 0.5 * (uf[i] + jf[i] * z0[i])) / inc
    return column


def _envelope(t: np.ndarray, y: np.ndarray, lo: float, hi: float) -> float:
    pick = (t >= lo) & (t < hi)
    return float(np.max(np.abs(y[pick]))) if np.any(pick) else 0.0


def check(
    sim_path: Path,
    probes: ProbeSet,
    freq: np.ndarray,
    z0: np.ndarray,
    excite: int,
    after_s: float,
) -> Settling | None:
    """How far the record so far is from settled. None before there is a stretch to compare."""
    records = []
    for name in [*probes.voltage, *probes.current]:
        t, y = read_probe(Path(sim_path) / name)
        if not _uniform(t):
            return None
        records.append((t, y))
    end = min(float(t[-1]) for t, _y in records)
    span = end - after_s
    dt = float(records[0][0][1] - records[0][0][0])
    length = SEGMENT * span
    if span <= 0 or length < MIN_SAMPLES * dt or end - 2 * length < 0:
        return None
    split_at = end - length
    freq = np.asarray(freq, dtype=float)
    now, before = [], []
    ratio = 0.0
    for t, y in records:
        keep = t <= end
        t, y = t[keep], y[keep]
        split = int(np.searchsorted(t, split_at, side="right"))
        head, total = _dft_two(t, y, freq, split)
        before.append(head)
        now.append(total)
        peak = float(np.max(np.abs(y))) if y.size else 0.0
        previous = _envelope(t, y, split_at - length, split_at)
        if peak > 0 and previous > QUIET * peak:
            ratio = max(ratio, _envelope(t, y, split_at, end + dt) / previous)
    n = len(probes.voltage)
    z0 = np.asarray(z0, dtype=float)
    s_now = _column(now[:n], now[n:], z0, excite)
    s_before = _column(before[:n], before[n:], z0, excite)
    factor = math.inf if ratio >= 1.0 else max(1.0, ratio / (1.0 - ratio))
    remaining = np.abs(s_now - s_before) * factor
    allowed = TOL * np.maximum(np.abs(s_now), FLOOR)
    s = s_now[:, excite]
    z_allowed = np.maximum(TOL * np.abs(1.0 - s * s) / 2.0, Z_FLOOR)
    allowed[:, excite] = np.minimum(allowed[:, excite], z_allowed)
    with np.errstate(divide="ignore", invalid="ignore"):
        share = np.where(np.isfinite(remaining), remaining / allowed, np.inf)
    per_freq = np.max(share, axis=1)
    per_freq = np.where(np.isfinite(per_freq), per_freq, np.inf)
    off = np.flatnonzero(per_freq > 1.0)
    band = (float(freq[off[0]]), float(freq[off[-1]])) if off.size else None
    return Settling(
        worst=float(np.max(per_freq)) if per_freq.size else math.inf,
        moving=float(off.size / max(per_freq.size, 1)),
        band=band,
        ratio=ratio,
        end_s=end,
    )


def describe(found: Settling) -> str:
    return (
        f"Converged at {found.end_s * 1e9:.4g} ns: every S entry has settled within {TOL:.0%} "
        f"(the driven port's input impedance too), counting the change still to come from how fast the port signals shrink."
    )


def progress(found: Settling) -> str:
    text = f"Not converged yet at {found.end_s * 1e9:.4g} ns: {found.moving:.0%} of the frequencies are still moving"
    if found.band is not None:
        lo, hi = found.band
        text += f", between {lo / 1e6:.4g} and {hi / 1e6:.4g} MHz"
    if math.isfinite(found.worst):
        text += f", up to {found.worst:.3g} times the {TOL:.0%} tolerance"
    if found.ratio >= 1.0:
        text += ". The port signals are not shrinking yet"
    return text + "."


@dataclass
class ConvergeWatch:
    sim_path: Path
    probes: ProbeSet
    freq: np.ndarray
    z0: np.ndarray
    excite: int
    pulse_hz: float
    log: object = print
    poll_s: float = POLL_S
    report_s: float = REPORT_S
    result: Settling | None = None
    last: Settling | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def check(self) -> Settling | None:
        return check(self.sim_path, self.probes, self.freq, self.z0, self.excite, pulse_end_s(self.pulse_hz))

    def _run(self) -> None:
        streak = 0
        reported = time.monotonic()
        while not self._stop.wait(self.poll_s):
            try:
                found = self.check()
            except Exception:  # noqa: BLE001 - a half-written probe must not end the run
                found = None
            if found is None or not found.settled:
                streak = 0
                if found is not None and time.monotonic() - reported >= self.report_s:
                    self.log(progress(found))
                    reported = time.monotonic()
                continue
            streak += 1
            if streak < 2:
                continue
            self.result = found
            (self.sim_path / "ABORT").write_text("converged\n", encoding="utf-8")
            self.log(describe(found))
            return


def begin(job: dict, sim_path: Path, probes: ProbeSet, freq, z0, excite: int) -> ConvergeWatch | None:
    """Start the watcher for an S-parameter job. The PDN field job stops on energy."""
    if job.get("stop") == "energy":
        return None
    watch = ConvergeWatch(
        Path(sim_path),
        probes,
        np.asarray(freq, dtype=float),
        np.asarray(z0, dtype=float),
        int(excite),
        source_hz(job),
        log=lambda text: print(text, flush=True),
    )
    watch.start()
    return watch


def finish(watch: ConvergeWatch | None, completed: bool | None) -> bool | None:
    """Stop the watcher. True when it stopped the run, or when the finished record has settled."""
    if watch is None:
        return completed
    watch.stop()
    (Path(watch.sim_path) / "ABORT").unlink(missing_ok=True)
    if watch.result is not None:
        return True
    try:
        last = watch.check()
    except Exception:  # noqa: BLE001 - a failed check leaves the openEMS verdict
        last = None
    if last is None:
        return completed
    if last.settled:
        watch.log(describe(last))
        return True
    watch.last = last
    return False


def report_unsettled(watch: ConvergeWatch | None) -> None:
    """Log the band still moving. Called when the tail fit did not finish the record either."""
    if watch is None or getattr(watch, "last", None) is None:
        return
    watch.log(progress(watch.last).replace("Not converged yet", "Did not converge", 1))
