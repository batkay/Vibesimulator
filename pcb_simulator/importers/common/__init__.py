"""Rules every importer shares. KiCad's behavior is the reference.

- ``stackup.py``: copper and dielectric layers with the defaults for missing values, and the assumed stackup.
- ``copper.py``: trace, zone, and pad-shape polygons.
- ``orient.py``: the one Y flip for Y-up formats (ODB++, IPC-2581).
- ``nets.py``: add a net name to the board's table.
- ``shapes.py``: drop a ring's repeated closing point, repair an invalid shape.
- ``plating.py``: whether a drill or hole is unplated.
- ``detect.py``: whether text is an IPC-2581 file.
- ``files.py``: walk folders without following symlinks.
- ``units.py``: inch to millimeter.
"""

from .copper import add_zone, place_shape, trace_copper
from .detect import is_ipc2581
from .files import walk_dirs
from .nets import remember_net
from .orient import flip_y
from .plating import is_unplated
from .shapes import clean_geometry, open_ring
from .stackup import copper_layer, dielectric_layer, finish_stackup
from .units import MM_PER_INCH

__all__ = [
    "MM_PER_INCH",
    "add_zone",
    "clean_geometry",
    "copper_layer",
    "dielectric_layer",
    "finish_stackup",
    "flip_y",
    "is_ipc2581",
    "is_unplated",
    "open_ring",
    "place_shape",
    "remember_net",
    "trace_copper",
    "walk_dirs",
]
