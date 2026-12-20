import json
import tempfile
from pathlib import Path

import numpy as np

import pcb_simulator.extrapolate.early_stop as es

es.MIN_WINDOW = 8
probes = es.ProbeSet(["port_ut_1"], ["port_it_1"])
src = Path(r"C:\Users\thoma\Documents\PCB_Projects\business_card\sims\.sim\current")
job = json.loads((src / "job.json").read_text())
fmax = job["f_max_hz"]
freq = np.linspace(fmax / job["n_freq"], fmax, job["n_freq"])
data = {n: es.read_probe(src / "exc_0" / n) for n in ("port_ut_1", "port_it_1")}


def zin(d):
    te, ue = es.read_probe(d / "port_ut_1")
    ti, ie = es.read_probe(d / "port_it_1")
    return (np.exp(-2j * np.pi * np.outer(freq, te)) @ ue) / (np.exp(-2j * np.pi * np.outer(freq, ti)) @ ie)


ref = zin(src / "exc_0" / "tail")
for ns in (50, 60, 70, 75, 80):
    d = Path(tempfile.mkdtemp())
    for n, (t, y) in data.items():
        k = t <= ns * 1e-9
        (d / n).write_text("\n".join(["% c", *(f"{a:.12e}\t{b:.12e}" for a, b in zip(t[k], y[k]))]) + "\n")
    z = zin(es.extend(d, probes, fmax))
    err = np.abs(z - ref) / np.abs(ref)
    worst = np.argsort(err)[-4:][::-1]
    print(ns, [(round(freq[k] / 1e6, 2), round(float(err[k]), 3), round(abs(ref[k]), 1)) for k in worst])
