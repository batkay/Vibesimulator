"""Board tab: the stackup note and the Stackup window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ..info_tip import note_with_info
from .layout_helpers import _fit, _show_side_dialog, _side_dialog


def _board_page(window) -> QWidget:
    window._stack_dialog = _side_dialog(window, "Stackup", window.stack_table, 640, 420)
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.addWidget(note_with_info(
        _fit("Copper thickness is stored. The S-parameter mesh does not use it. The PDN grid does. A port's reference is its second click."),
        "Stackup",
        "Copper thickness is stored and is not meshed, so the field solve misses sidewall capacitance. "
        "The PDN grid uses that thickness as the foil. εr and dielectric height set the plane capacitance. "
        "tanδ is the loss tangent at 10 GHz. The job stores Debye poles from 1 MHz to 200 GHz. "
        "The field solve uses them when this openEMS has the Debye updater. Otherwise the layer stays lossless. "
        "Blank or 0 is lossless either way. "
        "Each port's reference is the second click on Place, and that net stays in the crop.",
    ))
    stack = QPushButton("Stackup…")
    stack.clicked.connect(lambda: _show_side_dialog(window._stack_dialog))
    layout.addWidget(stack, 0, Qt.AlignmentFlag.AlignLeft)
    layout.addStretch(1)
    return page
