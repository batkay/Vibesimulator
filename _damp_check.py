import json
import tempfile
from pathlib import Path

import numpy as np

from pcb_simulator.extrapolate.early_stop import ProbeSet, extend, read_probe
from pcb_simulator.sim.stop.crossing import round_trip_s
from pcb_simulator.sim.stop.damping import damp, describe

src = Path(r"C:\Users\thoma\Documents\PCB_Projects\business_card\sims\.sim\current")
job = json.loads((src / "job.json").read_text())
fmax = job["f_max_hz"]
freq = np.linspace(fmax / job["n_freq"], fmax, job["n_freq"])
probes = ProbeSet(["port_ut_1"], ["port_it_1"])
z0 = np.array([50.0])
trip = round_trip_s(job)
print("f_max", fmax, "trip ns", trip * 1e9)
data = {n: read_probe(src / "exc_0" / n) for n in ("port_ut_1", "port_it_1")}


def cut_to(ns):
    d = Path(tempfile.mkdtemp())
    for name, (t, y) in data.items():
        keep = t <= ns * 1e-9
        lines = ["% cut", *(f"{a:.12e}\t{b:.12e}" for a, b in zip(t[keep], y[keep]))]
        (d / name).write_text("\n".join(lines) + "\n")
    return d


def zin(d, sigma=None):
    te, ue = read_probe(d / "port_ut_1")
    ti, ie = read_probe(d / "port_it_1")
    s = np.zeros_like(freq) if sigma is None else sigma
    U = (np.exp(-np.outer(s, te) - 2j * np.pi * np.outer(freq, te)) @ ue)
    I = (np.exp(-np.outer(s, ti) - 2j * np.pi * np.outer(freq, ti)) @ ie)
    return U / I


ref = zin(extend(cut_to(1e9), probes, fmax))
pick = [np.argmin(abs(freq - f)) for f in (1e6, 5e6, 13.5e6, 30e6, 50e6, 60e6, 63e6, 66e6, 90e6)]
for ns in (100, 200, 400, 1e9):
    d = cut_to(ns)
    found = damp(d, probes, freq, z0, 0, trip)
    raw = zin(d)
    print(f"--- cut {ns} ns")
    if found is None:
        print("quiet")
        continue
    print(describe("P1", found, freq))
    zd = 50 * (1 + found.column[:, 0]) / (1 - found.column[:, 0])
    for k in pick:
        print(f"  {freq[k]/1e6:6.1f} MHz ref {ref[k].real:9.1f}{ref[k].imag:+9.1f}j  raw {raw[k].real:9.1f}{raw[k].imag:+9.1f}j"
              f"  damped {zd[k].real:9.1f}{zd[k].imag:+9.1f}j  |err| raw {abs(raw[k]-ref[k])/abs(ref[k]):6.1%} damped {abs(zd[k]-ref[k])/abs(ref[k]):6.1%}")
    print("  min Re damped", zd.real.min(), "min Re raw", raw.real.min(), " max|Z| damped", abs(zd).max(), "raw", abs(raw).max())
