"""Settings tab: the solver Python button."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from .layout_helpers import _fit


def _settings_page(window) -> QWidget:
    button = QPushButton(window._solver_action.text())
    button.setMinimumWidth(0)
    button.clicked.connect(lambda _checked=False: window._solver_action.trigger())
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.addWidget(_fit(
        "Solver Python is a setting for this computer. "
        "Leave it empty to use the interpreter that launched the app. "
        "The dialog also holds the cell-count warnings. openEMS is not bundled."
    ))
    layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
    layout.addStretch(1)
    return page
