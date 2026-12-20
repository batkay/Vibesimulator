"""``results.npz``, written once every port has run."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def frequencies(job: dict) -> np.ndarray:
    n_freq = int(job.get("n_freq") or 401)
    f_max = float(job["f_max_hz"])
    return np.linspace(f_max / n_freq, f_max, n_freq)


def overall_decayed(flags: list[bool | None]) -> bool:
    """Unknown is reported as not decayed so the plot warns instead of hiding it."""
    known = [flag for flag in flags if flag is not None]
    return bool(known) and all(known)


def save_results(
    directory: Path, freq, S, z0, names: list[str], decayed: bool, waveforms: dict, S_tdr=None
) -> Path:
    """``S_tdr`` is the undamped matrix, written only when ``stop/damping.py`` changed ``S``."""
    out = Path(directory) / "results.npz"
    extra = {} if S_tdr is None else {"S_tdr": S_tdr}
    np.savez(
        out,
        freq=freq,
        S=S,
        z0=z0,
        port_names=np.array(names),
        decayed=np.array([decayed]),
        **extra,
        **waveforms,
    )
    return out
