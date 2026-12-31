"""Small sizing helpers shared by the window and the shelf."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QListWidget, QSizePolicy


class FitLabel(QLabel):
    """Note that wraps inside the pane. The minimum width is the longest word, not the whole line."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setWordWrap(True)

    def minimumSizeHint(self) -> QSize:
        metrics = self.fontMetrics()
        words = [part for part in self.text().replace("\n", " ").split(" ") if part]
        width = max((metrics.horizontalAdvance(word) for word in words), default=0)
        return QSize(width, metrics.lineSpacing())

    def sizeHint(self) -> QSize:
        return self.minimumSizeHint()


def flex_width(widget) -> None:
    """Let a widget shrink to the pane. Its text elides instead of widening the column."""
    widget.setMinimumWidth(0)
    widget.setSizePolicy(QSizePolicy.Policy.Ignored, widget.sizePolicy().verticalPolicy())


def flex_combo(combo: QComboBox) -> None:
    """Size the closed combo to the pane. The popup still shows the full item text."""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(8)
    flex_width(combo)


def beside(control, button) -> QHBoxLayout:
    """Control with a ? on the right. The control keeps the group box as its parent."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(2)
    control.setMinimumWidth(0)
    control.setSizePolicy(QSizePolicy.Policy.Ignored, control.sizePolicy().verticalPolicy())
    row.addWidget(control, 1)
    row.addWidget(button)
    return row


def clip_list(widget: QListWidget) -> None:
    """Elide long net and port names instead of scrolling the list sideways."""
    widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    widget.setTextElideMode(Qt.TextElideMode.ElideMiddle)
    flex_width(widget)
