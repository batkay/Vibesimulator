"""Height of a page or a dialog body at a given width. The ribbon and the run dialogs size from this."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QStyle, QVBoxLayout, QWidget

from ..flow_layout import FlowHost, FlowLayout
from ..info_tip import NoteWithInfo


_QWIDGETSIZE_MAX = 16_777_215


def _content_height(widget: QWidget | None, width: int, every_page: bool = False) -> int:
    """Height of the visible controls at this width, with no extra stretch."""
    if widget is None or width <= 0:
        return 0
    if isinstance(widget, QStackedWidget):
        lay = widget.layout()
        margins = lay.contentsMargins() if lay is not None else widget.contentsMargins()
        inner = max(1, width - margins.left() - margins.right())
        if every_page and widget.count():
            body = max(_content_height(widget.widget(index), inner, True) for index in range(widget.count()))
        else:
            body = _content_height(widget.currentWidget(), inner, every_page)
        return body + margins.top() + margins.bottom()
    if isinstance(widget, (FlowHost, NoteWithInfo)) or (isinstance(widget, QLabel) and widget.wordWrap()):
        height = widget.heightForWidth(max(1, width))
        if height < 0:
            height = widget.sizeHint().height()
        return _clamp_widget(widget, height)
    if type(widget) is QWidget and widget.layout() is not None:
        return _clamp_widget(widget, _layout_height(widget.layout(), width, every_page))
    height = max(widget.sizeHint().height(), widget.minimumSizeHint().height())
    return _clamp_widget(widget, height)


def _clamp_widget(widget: QWidget, height: int) -> int:
    cap = widget.maximumHeight()
    if 0 < cap < _QWIDGETSIZE_MAX:
        height = min(height, cap)
    floor = widget.minimumHeight()
    if 0 < floor < _QWIDGETSIZE_MAX:
        height = max(height, min(floor, cap if 0 < cap < _QWIDGETSIZE_MAX else floor))
    return max(0, height)


def _layout_height(layout, width: int, every_page: bool = False) -> int:
    if isinstance(layout, FlowLayout):
        return layout.heightForWidth(width)
    margins = layout.contentsMargins()
    inner = max(1, width - margins.left() - margins.right())
    if isinstance(layout, QVBoxLayout):
        return _box_height(layout, inner, vertical=True, every_page=every_page) + margins.top() + margins.bottom()
    if isinstance(layout, QHBoxLayout):
        return _box_height(layout, inner, vertical=False, every_page=every_page) + margins.top() + margins.bottom()
    if layout.hasHeightForWidth():
        height = layout.heightForWidth(width)
        if height > 0:
            return height
    return max(0, layout.sizeHint().height())


def _box_height(layout, inner: int, vertical: bool, every_page: bool = False) -> int:
    space = _gap(layout, vertical)
    if vertical:
        heights = []
        for index in range(layout.count()):
            item = layout.itemAt(index)
            if item is None or _is_stretch(item):
                continue
            height = _item_height(item, inner, every_page)
            if height is None:
                continue
            heights.append(height)
        if not heights:
            return 0
        return sum(heights) + space * (len(heights) - 1)
    tallest = 0
    for index in range(layout.count()):
        item = layout.itemAt(index)
        if item is None or _is_stretch(item):
            continue
        hint_w = item.sizeHint().width()
        child_w = hint_w if hint_w > 1 else inner
        height = _item_height(item, child_w, every_page)
        if height is not None:
            tallest = max(tallest, height)
    return tallest


def _item_height(item, width: int, every_page: bool = False) -> int | None:
    widget = item.widget()
    if widget is not None:
        # A stack page that is not showing is hidden. The uniform ribbon still has to fit it.
        if widget.isHidden() and not every_page:
            return None
        return _content_height(widget, width, every_page)
    sub = item.layout()
    if sub is not None:
        return _layout_height(sub, width)
    return max(0, item.sizeHint().height())


def _is_stretch(item) -> bool:
    spacer = item.spacerItem()
    if spacer is None:
        return False
    return spacer.sizeHint().height() == 0 and bool(spacer.expandingDirections() & Qt.Orientation.Vertical)


def _gap(layout, vertical: bool) -> int:
    space = layout.spacing()
    if space >= 0:
        return space
    parent = layout.parentWidget()
    if parent is None:
        return 6
    metric = (
        QStyle.PixelMetric.PM_LayoutVerticalSpacing
        if vertical
        else QStyle.PixelMetric.PM_LayoutHorizontalSpacing
    )
    value = parent.style().pixelMetric(metric)
    return 6 if value < 0 else value
