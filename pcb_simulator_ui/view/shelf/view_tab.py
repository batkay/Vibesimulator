"""View tab: Layers, Recenter, Measure, and the Nets window."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ..info_tip import info_button, note_with_info
from .layout_helpers import _fit, _show_side_dialog, _side_dialog


def _view_page(window) -> QWidget:
    window._nets_dialog = _side_dialog(window, "Nets", window.net_list, 320, 480)
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.addWidget(note_with_info(
        _fit("Layers is on the right. Recenter fits the board. Measure reads a length. Nets… chooses what is simulated."),
        "Checked nets",
        "Checked nets are simulated. Each port's reference net is always kept. With nothing checked, every net in the region is kept. "
        "Layers lists every copper layer. Uncheck one to hide it on the board.",
    ))
    row = QHBoxLayout()
    layers = QPushButton("Layers")
    layers.setCheckable(True)
    layers.setChecked(True)
    layers.clicked.connect(lambda checked=False: window._toggle_layers_panel(bool(checked)))
    window._layers_button = layers
    row.addWidget(layers)
    row.addWidget(info_button(
        "Layers",
        "Opens the layer list on the right of the board. Uncheck a layer to hide it. Edge.Cuts is the board outline.",
    ))
    recenter = QPushButton("Recenter")
    recenter.clicked.connect(window.view.zoom_fit)
    row.addWidget(recenter)
    row.addWidget(info_button(
        "Recenter",
        "Fits the whole board in the window and puts it back in the center. The zoom you had is replaced by that fit.",
    ))
    measure = QPushButton("Measure")
    measure.setCheckable(True)
    measure.clicked.connect(lambda _checked=False: window._set_tool("measure"))
    window._tool_group.addButton(measure)
    window._tool_buttons["measure"] = measure
    row.addWidget(measure)
    row.addWidget(info_button(
        "Measure",
        "Click two points. On a trace, the length follows the copper. On a pour, or on a port's reference net, it is the straight line. "
        "Each line stays. Delete removes the selected one. Pan / select, then click, picks one later.",
    ))
    nets = QPushButton("Nets…")
    nets.clicked.connect(lambda: _show_side_dialog(window._nets_dialog))
    row.addWidget(nets)
    row.addWidget(info_button(
        "Nets",
        "Checked nets are simulated. Each port's reference net is always kept. With nothing checked, every net in the region is kept.",
    ))
    row.addStretch(1)
    layout.addLayout(row)
    layout.addStretch(1)
    return page
