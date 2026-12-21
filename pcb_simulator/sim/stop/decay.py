"""Whether openEMS stopped before the step cap."""

from __future__ import annotations

from pathlib import Path


def stopped_before_cap(sim_path: Path, nr_ts: int) -> bool | None:
    """True when openEMS stopped before Max timesteps: the energy limit, or an ``ABORT`` file."""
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
