"""Small builders every tab shares: labeled fields, button rows, lists, and the dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..widgets import FitLabel, clip_list
from .sizing import _QWIDGETSIZE_MAX, _content_height, _gap, _layout_height


def _spin(low: float, high: float, value: float, decimals: int, suffix: str) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(low, high)
    box.setDecimals(decimals)
    box.setValue(value)
    box.setSuffix(suffix)
    box.setMinimumWidth(0)
    return box


def _flex_list() -> QListWidget:
    widget = QListWidget()
    widget.setMinimumHeight(80)
    clip_list(widget)
    widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    return widget


def _note_page(text: str) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.addWidget(_fit(text))
    layout.addStretch(1)
    return page


def _flow_field(text: str, control: QWidget) -> QWidget:
    """Labeled editor in a wrapping row.

    The wrapping row sizes each field from its size hint. An Ignored policy
    drops the editor out of that hint, so the box is given no width.
    """
    return _labeled(text, _flow_item(control))


def _flow_item(control: QWidget) -> QWidget:
    """Give a wrapping-row item, and anything inside it, a width from its size hint."""
    control.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
    for child in control.findChildren(QWidget):
        policy = child.sizePolicy()
        if policy.horizontalPolicy() == QSizePolicy.Policy.Ignored:
            child.setSizePolicy(QSizePolicy.Policy.Preferred, policy.verticalPolicy())
    return control


def _labeled(text: str, control) -> QWidget:
    host = QWidget()
    host.setMinimumWidth(0)
    row = QHBoxLayout(host)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(4)
    label = QLabel(text)
    row.addWidget(label)
    if isinstance(control, QWidget):
        row.addWidget(control, 1)
    return host


def _row_button(button: QPushButton, info: QPushButton) -> QWidget:
    host = QWidget()
    row = QHBoxLayout(host)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(2)
    row.addWidget(button)
    row.addWidget(info)
    return host


def _beside_layout(control, button) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(2)
    control.setMinimumWidth(0)
    row.addWidget(control, 1)
    row.addWidget(button)
    return row


def _fit(text: str):
    return FitLabel(text)


def _show_dialog(dialog: QDialog) -> None:
    _fit_dialog(dialog)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()


def _show_side_dialog(dialog: QDialog) -> None:
    """Show a list dialog at the size it was given. Do not shrink it to a short ribbon."""
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()


def _side_dialog(window, title: str, body: QWidget, width: int, height: int) -> QDialog:
    body.setMaximumHeight(_QWIDGETSIZE_MAX)
    body.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    dialog = QDialog(window)
    dialog.setWindowTitle(title)
    dialog.setModal(False)
    layout = QVBoxLayout(dialog)
    layout.addWidget(body, 1)
    close = QPushButton("Close")
    close.clicked.connect(dialog.hide)
    layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
    dialog.resize(width, height)
    return dialog


def _dialog(window, title: str, body: QWidget, run_button: QPushButton, width: int = 520) -> QDialog:
    dialog = QDialog(window)
    dialog.setWindowTitle(title)
    dialog.setModal(False)
    layout = QVBoxLayout(dialog)
    layout.addWidget(body)
    row = QHBoxLayout()
    row.addWidget(run_button, 1)
    cancel = QPushButton("Cancel")
    cancel.setEnabled(window.cancel_btn.isEnabled())
    cancel.clicked.connect(lambda _checked=False: window.cancel_simulation())
    window._extra_cancels.append(cancel)
    row.addWidget(cancel)
    close = QPushButton("Close")
    close.clicked.connect(dialog.hide)
    row.addWidget(close)
    layout.addLayout(row)
    dialog._fit_body = body
    dialog._fit_width = width
    _fit_dialog(dialog)
    return dialog


def _fit_dialog(dialog: QDialog) -> None:
    """Size a run dialog to its controls at the width it will actually use."""
    body = getattr(dialog, "_fit_body", None)
    width = getattr(dialog, "_fit_width", 0)
    layout = dialog.layout()
    if body is None or layout is None or width < 40:
        return
    body.ensurePolished()
    margins = layout.contentsMargins()
    inner = max(1, width - margins.left() - margins.right())
    content = _content_height(body, inner)
    row = layout.itemAt(layout.count() - 1)
    row_h = _layout_height(row.layout(), inner) if row is not None and row.layout() is not None else 0
    height = content + row_h + _gap(layout, True) + margins.top() + margins.bottom() + 6
    parent = dialog.parentWidget()
    if parent is not None and parent.height() > 240:
        height = min(height, parent.height() - 48)
    dialog.resize(width, max(height, 120))
