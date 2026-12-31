"""S, Z, and TDR plots, and the PDN page. Renormalizing the display does not rerun the solver.

- `view.py`: `ResultsView`, its signals, the tab bar, the banner, and which page draws each tab.
- `chart.py`: the figure, its toolbar, Clear points, and the pop-out chart window.
- `navigation.py`: drag-to-zoom, Home, and refitting the axes to the samples in view.
- `hover.py`: hover tooltip, the TDR probe sent to the board, and clicked points.
- `curves.py`: port choice, Display Z0, εeff, and the Sij check list.
- `s_page.py`: Magnitude and Phase.
- `smith_page.py`: Smith.
- `z_page.py`: Z.
- `tdr_page.py`: TDR, single-ended and differential.
- `waveform_page.py`: v(t).
- `pdn_page.py`: PDN drop table, load choice, overlay buttons, and |Z|.
"""

import matplotlib

matplotlib.use("QtAgg")

from .view import DECAY_NOTICE, ResultsView  # noqa: E402

__all__ = ["DECAY_NOTICE", "ResultsView"]
