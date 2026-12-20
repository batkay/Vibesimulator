"""When an S-parameter excitation stops, and whether that counts as finished.

The Stop dropdown on the Run tab is the job key ``stop``:

- ``energy``: Max timesteps is the only step cap. The energy limit ends the run.
- ``tail``: the tail fit in ``pcb_simulator/extrapolate`` ends the run once two
  fits agree, then continues the record. Energy and Max timesteps are the backstop.
- ``crossing``: ``crossing.py`` lowers the step cap to one trace round trip.

``decay.py`` reads the openEMS stats files to decide whether a run finished.
"""

from .crossing import apply_stop, crossing_steps
from .decay import SETTLED_ENERGY, completed, energy_left, stopped_before_cap

STOP_MODES = ("energy", "tail", "crossing")

__all__ = [
    "STOP_MODES",
    "SETTLED_ENERGY",
    "apply_stop",
    "completed",
    "crossing_steps",
    "energy_left",
    "stopped_before_cap",
]
