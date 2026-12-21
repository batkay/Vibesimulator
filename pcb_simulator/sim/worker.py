"""Run one job directory with openEMS.

Launch with the solver interpreter, not the GUI interpreter:

    python -m pcb_simulator.sim.worker path/to/job_dir

Progress lines are ``PCB_SIM`` plus a JSON object. Results land in
``results.npz``. Exit 0 on success, 2 if openEMS cannot be imported, 3 on a
geometry or solver error.

Where each part lives:
``build/`` the openEMS model, ``stop/`` when a run finishes, ``dielectric/``
the tanδ fit, ``excitation.py`` one port's run, ``results_file.py`` the
output file, ``pcb_simulator/extrapolate`` the automatic tail fit.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

import numpy as np

from .build.grid import cell_counts
from .events import emit
from .excitation import run_excitation
from .job import load_job
from .results_file import frequencies, overall_decayed, save_results
from .source import pulse_s, source_hz
from .threads import thread_count


def run_directory(directory: Path) -> int:
    job_path = directory / "job.json"
    if not job_path.is_file():
        emit({"event": "error", "message": f"No job.json in {directory}"})
        return 3
    job = load_job(job_path)
    if source_hz(job) > float(job["f_max_hz"]) * (1 + 1e-9):
        print(
            f"Source bandwidth {source_hz(job) / 1e6:.4g} MHz, wider than f max, so the pulse ends after "
            f"{pulse_s(job) * 1e9:.3g} ns. S is still plotted up to f max.",
            flush=True,
        )
    try:
        import CSXCAD  # noqa: F401
        import openEMS  # noqa: F401
    except Exception as exc:
        emit({"event": "error", "message": f"openEMS is not importable in this Python: {exc}"})
        return 2
    n_ports = len(job["ports"])
    if n_ports < 1:
        emit({"event": "error", "message": "The job has no ports"})
        return 3
    freq = frequencies(job)
    emit({"event": "start", "cells": list(cell_counts(job["mesh"])), "ports": n_ports})
    S = np.zeros((len(freq), n_ports, n_ports), dtype=complex)
    S_tdr = np.zeros_like(S)
    damped = False
    z0 = np.array([float(port["R"]) for port in job["ports"]], dtype=float)
    names = [port["name"] for port in job["ports"]]
    threads = thread_count(job.get("threads"))
    emit({"event": "threads", "count": threads})
    waveforms: dict = {}
    flags: list[bool | None] = []
    for k in range(n_ports):
        try:
            result = run_excitation(directory, job, k, freq, z0, threads)
        except Exception as exc:
            emit({"event": "error", "message": str(exc), "trace": traceback.format_exc()})
            return 3
        S[:, :, k] = result.s_column
        S_tdr[:, :, k] = result.s_column if result.tdr_column is None else result.tdr_column
        damped = damped or result.tdr_column is not None
        waveforms[f"t_{k}"] = result.time_s
        waveforms[f"v_{k}"] = result.voltage
        waveforms[f"i_{k}"] = result.current
        flags.append(result.decayed)
    decayed = overall_decayed(flags)
    out = save_results(directory, freq, S, z0, names, decayed, waveforms, S_tdr if damped else None)
    emit({"event": "done", "results": str(out), "decayed": decayed})
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print("usage: python -m pcb_simulator.sim.worker JOB_DIR", file=sys.stderr)
        return 3
    try:
        return run_directory(Path(argv[0]))
    except Exception as exc:
        emit({"event": "error", "message": str(exc), "trace": traceback.format_exc()})
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
