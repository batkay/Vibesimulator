"""What ``sim/excitation.py`` calls for the tail fit on an S-parameter run.

``begin`` starts a ``TailWatch`` on one excitation before ``fdtd.Run``.
``finish`` stops it, removes ``ABORT``, and writes the extended probes. It
returns the folder ``CalcPort`` should read and whether the record counts as
finished. Convergence is preferred: a record that already settled keeps its
samples, even if the tail fits also agreed. One that ended without settling
is extended only when the fits agree; otherwise it keeps the recorded samples.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ..sim.source import source_hz
from .early_stop import COVERAGE, ProbeSet, TailWatch, describe, extend


def _log(text: str) -> None:
    print(text, flush=True)


def probe_set(ports) -> ProbeSet:
    """First voltage and current probe of every openEMS port, in port order."""
    return ProbeSet(
        [str(port.U_filenames[0]) for port in ports],
        [str(port.I_filenames[0]) for port in ports],
    )


def begin(job: dict, sim_path: Path, ports, freq: np.ndarray, z0: np.ndarray, excite: int) -> TailWatch | None:
    """Watch an S-parameter excitation. The PDN field job stops on energy and is left alone."""
    if job.get("stop") == "energy":
        return None
    watch = TailWatch(
        Path(sim_path),
        probe_set(ports),
        np.asarray(freq, dtype=float),
        np.asarray(z0, dtype=float),
        int(excite),
        source_hz(job),
        log=_log,
    )
    watch.start()
    return watch


def finish(watch: TailWatch | None, sim_path: Path, completed: bool | None) -> tuple[Path, bool | None]:
    sim_path = Path(sim_path)
    if watch is None:
        return sim_path, completed
    watch.stop()
    (sim_path / "ABORT").unlink(missing_ok=True)
    if completed is True:
        return sim_path, True
    found = watch.result
    if found is None:
        try:
            last = watch.check()
        except Exception:  # noqa: BLE001 - a failed fit leaves the plain record
            last = None
        if last is not None and last.coverage >= COVERAGE:
            found = last
            _log(describe(found).replace("Stopped early: two", "At the end of the record, two", 1))
    if found is None:
        _log("Tail fit: the two fits never agreed, so this excitation uses the recorded samples only.")
        return sim_path, completed
    out = extend(sim_path, watch.probes, watch.f_max_hz)
    if out is None:
        _log("Tail fit: the record could not be fitted, so this excitation uses the recorded samples only.")
        return sim_path, completed
    return out, True
