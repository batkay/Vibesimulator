"""File tab: one button per file action, and the saved state."""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget

from ..flow_layout import FlowHost
from .layout_helpers import _fit


def _file_page(window) -> QWidget:
    host = FlowHost()
    flow = host.layout()
    for action in window._file_actions:
        button = QPushButton(action.text())
        button.setMinimumWidth(0)
        button.clicked.connect(lambda _checked=False, item=action: item.trigger())
        action.changed.connect(lambda item=action, btn=button: btn.setText(item.text()))
        flow.addWidget(button)
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(6, 6, 6, 6)
    window.file_project_name = _fit("")
    window.file_project_name.hide()
    window.file_save_state = _fit(
        "Open a board or a project. Save writes a project folder. The original board file is not modified."
    )
    layout.addWidget(window.file_project_name)
    layout.addWidget(window.file_save_state)
    layout.addWidget(host)
    layout.addStretch(1)
    return page
