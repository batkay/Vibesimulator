"""One openEMS run with one port driven, written to ``exc_k/``."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..calc.s_parameters import s_column
from ..calc.waveforms import port_waveforms
from ..extrapolate import run_hook as tail_hook
from .build import build
from .build.grid import cell_counts, min_cell_mm
from .events import emit
from .operator_watch import operator_watch
from .stop import converge, round_trip_s, stopped_before_cap
from .stop.damping import damp
from .stop.damping import describe as describe_damping


@dataclass
class Excitation:
    s_column: np.ndarray
    time_s: np.ndarray
    voltage: np.ndarray
    current: np.ndarray
    decayed: bool | None
    tdr_column: np.ndarray | None = None


def _fresh_folder(path: Path) -> Path:
    path = path.resolve()
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True)
    return path


def run_excitation(directory: Path, job: dict, k: int, freq: np.ndarray, z0: np.ndarray, threads: int) -> Excitation:
    """Drive port ``k``. Raises on a geometry or solver failure."""
    names = [port["name"] for port in job["ports"]]
    n_ports = len(names)
    emit({"event": "excite", "index": k, "count": n_ports, "port": names[k]})
    sim_path = _fresh_folder(directory / f"exc_{k}")
    emit(
        {
            "event": "geometry",
            "metals": len(job["metals"]),
            "vias": len(job["vias"]),
            "dielectric": sum(len(mat["polygons"]) for mat in job["materials"]),
        }
    )
    fdtd, ports = build(
        job,
        k,
        tick=lambda done, total: emit({"event": "geometry", "done": done, "total": total}),
    )
    nx, ny, nz = cell_counts(job["mesh"])
    fields = {
        "cells": int(nx * ny * nz),
        "min_mm": round(min_cell_mm(job["mesh"]), 4),
        "port": names[k],
        "index": k,
        "count": n_ports,
    }
    probes = tail_hook.probe_set(ports)
    settle = converge.begin(job, sim_path, probes, freq, z0, k)
    tail = tail_hook.begin(job, sim_path, ports, freq, z0, k)
    try:
        with operator_watch(fields, sim_path):
            try:
                fdtd.Run(str(sim_path), verbose=1, numThreads=threads, dump_statistics=True)
            except TypeError:
                fdtd.Run(str(sim_path))
    except BaseException:
        for watch in (settle, tail):
            if watch is not None:
                watch.stop()
        raise
    flag = converge.finish(settle, stopped_before_cap(sim_path, int(job["nr_ts"])))
    probe_path, flag = tail_hook.finish(tail, sim_path, flag)
    if flag is not True:
        converge.report_unsettled(settle)
    try:
        for index, port in enumerate(ports):
            port.CalcPort(str(probe_path), freq, ref_impedance=z0[index])
        column = s_column([port.uf_ref for port in ports], ports[k].uf_inc)
        time_s, voltage, current = port_waveforms(ports, k)
        damped = None
        if flag is not True:
            damped = damp(probe_path, probes, freq, z0, k, round_trip_s(job))
    except Exception as exc:
        raise RuntimeError(f"Post-processing excitation {k + 1} failed: {exc}") from exc
    if damped is None:
        return Excitation(column, time_s, voltage, current, flag)
    print(describe_damping(names[k], damped, freq), flush=True)
    return Excitation(damped.column, time_s, voltage, current, flag, tdr_column=column)
