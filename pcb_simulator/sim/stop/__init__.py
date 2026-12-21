"""When an S-parameter excitation stops, and whether that counts as finished.

An S-parameter run prefers convergence: ``converge.py`` ends the excitation
once every S entry has settled. If that has not happened and the tail fit in
``pcb_simulator/extrapolate`` agrees, the fit ends the run and continues the
record. The job key ``stop`` stays ``converged`` for that run. An older job
with ``tail`` does the same thing.

The PDN field job is ``energy``: openEMS's energy limit ends it. Every mode
stops at Max timesteps. ``decay.py`` reads the openEMS stats files,
``damping.py`` keeps an unsettled result finite, ``crossing.py`` measures the
trace round trip.
"""

from .converge import ENERGY_FLOOR
from .crossing import round_trip_s
from .decay import stopped_before_cap

STOP_MODES = ("converged", "tail")
JOB_STOPS = (*STOP_MODES, "energy")

__all__ = [
    "ENERGY_FLOOR",
    "JOB_STOPS",
    "STOP_MODES",
    "round_trip_s",
    "stopped_before_cap",
]
