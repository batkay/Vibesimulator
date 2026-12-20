import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, "tests")
from test_damping import PROBES, _coil_folder, _z_from  # noqa: E402
from test_extrapolate import FC, R0, _coil_response, _z  # noqa: E402

from pcb_simulator.sim.stop.damping import damp  # noqa: E402

freq = np.linspace(FC / 80, FC, 80)
tf, uf, i_f = _coil_response(3e-6)
truth = _z(tf, uf, i_f, freq)
for ns in (120, 160, 200, 250, 300, 400):
    d = Path(tempfile.mkdtemp())
    _coil_folder(d, ns * 1e-9)
    t, u, i = _coil_response(ns * 1e-9)
    raw = _z(t, u, i, freq)
    found = damp(d, PROBES, freq, np.array([R0]), 0, 2e-9)
    if found is None:
        print(ns, "quiet", "raw minRe/max", raw.real.min() / abs(raw).max())
        continue
    z = _z_from(found.column)
    e_raw = np.abs(raw - truth) / np.abs(truth)
    e_d = np.abs(z - truth) / np.abs(truth)
    print(ns, f"left {found.left:.3f} raw minRe/max {raw.real.min()/abs(raw).max():.3f} damped {z.real.min()/abs(z).max():.3f}"
          f" median err raw {np.median(e_raw):.3f} damped {np.median(e_d):.3f} max raw {e_raw.max():.2f} damped {e_d.max():.2f}")
