"""Build the JSON job the solver worker runs.

The mesh in the job is the mesh the preview drew. The worker does not invent
a second grid.

``signal.py`` is the S-parameter job and ``pdn.py`` the PDN field job.
``payload.py`` is the body both share, ``port_trim.py`` shortens a port to its
gap, ``copper.py`` adds foil thickness and conductivity, ``pdn_parts.py``
places the VRM, loads, and parts, and ``files.py`` reads and writes ``job.json``.
"""

from .files import load_job, write_job
from .pdn import pdn_mesh_settings, prepare_pdn
from .pdn_parts import PDN_PORT_OHM
from .port_trim import trim_to_gap
from .signal import prepare

__all__ = [
    "PDN_PORT_OHM",
    "load_job",
    "pdn_mesh_settings",
    "prepare",
    "prepare_pdn",
    "trim_to_gap",
    "write_job",
]
