"""Whether an excitation finished the window the run asked for."""

from __future__ import annotations

from pathlib import Path

# A crossing stop with more energy left than this has cut off a ringing or
# slowly draining board. About 3% of the peak field amplitude.
SETTLED_ENERGY = 1e-3


def stopped_before_cap(sim_path: Path, nr_ts: int) -> bool | None:
    """True when openEMS stopped before the timestep cap, which is the energy limit."""
    stats = Path(sim_path) / "openEMS_stats.txt"
    if not stats.is_file():
        return None
    for line in stats.read_text(encoding="utf-8", errors="ignore").splitlines():
        if "number of iterations" in line.lower():
            try:
                iterations = int(float(line.split()[0]))
            except ValueError:
                return None
            return iterations < int(nr_ts)
    return None


def energy_left(sim_path: Path) -> float | None:
    """Last logged energy over the peak, from ``openEMS_run_stats.txt``."""
    stats = Path(sim_path) / "openEMS_run_stats.txt"
    if not stats.is_file():
        return None
    values = []
    for line in stats.read_text(encoding="utf-8", errors="ignore").splitlines():
        parts = line.split()
        if len(parts) < 4 or line.lstrip().startswith("%"):
            continue
        try:
            values.append(float(parts[3]))
        except ValueError:
            continue
    peak = max(values, default=0.0)
    if peak <= 0:
        return None
    return values[-1] / peak


def completed(flag: bool | None, job: dict, left: float | None = None) -> bool | None:
    """True when this excitation finished the window the run asked for.

    Stopping on the energy limit is complete. Stopping at the trace round trip
    is complete only when the energy had also fallen below ``SETTLED_ENERGY``
    of its peak. Stopping on the typed step cap before that trip is not.
    None stays None so a missing stats file is still reported as unfinished.
    """
    if flag is None:
        return None
    if flag:
        return True
    if job.get("stop_kind") != "trace":
        return False
    return left is not None and left <= SETTLED_ENERGY
