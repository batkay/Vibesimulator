import json
import sys
import tempfile
from pathlib import Path

import numpy as np

import pcb_simulator.extrapolate.early_stop as es

sys.path.insert(0, "tests")
from test_extrapolate import FC, R0, _coil_response  # noqa: E402

es.MIN_WINDOW = 8


def rel_and_err(d, probes, freq, z0, pulse_hz, ref):
    after = es.pulse_end_s(pulse_hz)
    s = es.predict(d, probes, freq, z0, 0, after, es.SHORT)
    l = es.predict(d, probes, freq, z0, 0, after, es.LONG)
    if not s or not l:
        return None
    sl = l[0][:, 0]
    rel = 2 * np.abs(s[0][:, 0] - sl) / np.maximum(np.abs(1 - sl * sl), 1e-6)
    out = es.extend(d, probes, pulse_hz)
    te, ue = es.read_probe(out / "port_ut_1")
    ti, ie = es.read_probe(out / "port_it_1")
    z = (np.exp(-2j * np.pi * np.outer(freq, te)) @ ue) / (np.exp(-2j * np.pi * np.outer(freq, ti)) @ ie)
    err = np.abs(z - ref) / np.abs(ref)
    return np.quantile(rel, 0.98), np.max(rel), np.quantile(err, 0.98), np.max(err)


def cutter(data):
    def cut(ns):
        d = Path(tempfile.mkdtemp())
        for n, (t, y) in data.items():
            k = t <= ns * 1e-9
            (d / n).write_text("\n".join(["% c", *(f"{a:.12e}\t{b:.12e}" for a, b in zip(t[k], y[k]))]) + "\n")
        return d
    return cut


probes = es.ProbeSet(["port_ut_1"], ["port_it_1"])
z0 = np.array([50.0])

print("=== real coil, 1.25 ns samples, pulse 100 MHz")
src = Path(r"C:\Users\thoma\Documents\PCB_Projects\business_card\sims\.sim\current")
job = json.loads((src / "job.json").read_text())
fmax = job["f_max_hz"]
freq = np.linspace(fmax / job["n_freq"], fmax, job["n_freq"])
data = {n: es.read_probe(src / "exc_0" / n) for n in ("port_ut_1", "port_it_1")}
t_u, _ = data["port_ut_1"]
te, ue = es.read_probe(src / "exc_0" / "tail" / "port_ut_1")
ti, ie = es.read_probe(src / "exc_0" / "tail" / "port_it_1")
ref = (np.exp(-2j * np.pi * np.outer(freq, te)) @ ue) / (np.exp(-2j * np.pi * np.outer(freq, ti)) @ ie)
cut = cutter(data)
for ns in np.arange(40, 128, 5.0):
    r = rel_and_err(cut(ns), probes, freq, z0, fmax, ref)
    if r:
        print(f"cut {ns:5.1f} ns  agree q98 {r[0]:.4f} max {r[1]:.3f}   true err q98 {r[2]:.4f} max {r[3]:.3f}")

for pulse_hz, label in ((FC, "pulse = f max"), (5 * FC, "pulse = 5 x f max")):
    print(f"=== synthetic coil, {label}")
    import test_extrapolate as te_mod

    def response(t_end, fc=pulse_hz):
        old = te_mod.FC
        te_mod.FC = fc
        try:
            return _coil_response(t_end)
        finally:
            te_mod.FC = old

    freq = np.linspace(FC / 401, FC, 401)
    tf, uf, i_f = response(3e-6)
    ref = (np.exp(-2j * np.pi * np.outer(freq, tf)) @ uf) / (np.exp(-2j * np.pi * np.outer(freq, tf)) @ i_f)
    for ns in (30, 40, 50, 60, 80, 100, 130):
        t, u, i = response(ns * 1e-9)
        d = Path(tempfile.mkdtemp())
        for n, y in (("port_ut_1", u), ("port_it_1", i)):
            (d / n).write_text("\n".join(["% c", *(f"{a:.12e}\t{b:.12e}" for a, b in zip(t, y))]) + "\n")
        r = rel_and_err(d, probes, freq, z0, pulse_hz, ref)
        if r:
            print(f"cut {ns:5.1f} ns  agree q98 {r[0]:.4f} max {r[1]:.3f}   true err q98 {r[2]:.4f} max {r[3]:.3f}")
        else:
            print(f"cut {ns:5.1f} ns  no fit")
