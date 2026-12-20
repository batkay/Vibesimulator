"""The tab row plus one panel. A click on the open tab hides the panel."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QSizePolicy, QStackedWidget, QTabBar, QVBoxLayout, QWidget

from .sizing import _QWIDGETSIZE_MAX, _content_height


class _Shelf(QWidget):
    """Tab row plus one page. Every tab is the same height, and that height is in the layout."""

    def __init__(self) -> None:
        super().__init__()
        self._open = True
        self._shown = -1
        self._placing = False
        self._host: QWidget | None = None
        self._bar = QTabBar()
        self._bar.setDocumentMode(True)
        self._bar.setExpanding(False)
        self._bar.setDrawBase(True)
        self._bar.tabBarClicked.connect(self._on_tab_clicked)
        self._stack = QStackedWidget()
        self._panel = QFrame()
        self._panel.setObjectName("shelfPanel")
        self._panel.setFrameShape(QFrame.Shape.StyledPanel)
        self._panel.setAutoFillBackground(True)
        self._panel.setStyleSheet("QFrame#shelfPanel { background-color: palette(window); border: 1px solid palette(mid); }")
        self._scroll = QScrollArea()
        self._scroll.setObjectName("shelfScroll")
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setWidget(self._stack)
        # The stack's size hint is its tallest page. Ignored lets a short tab use the
        # ribbon height, and the minimum set in _fit_page_scroll is what makes Place scroll.
        self._stack.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Ignored)
        panel_layout = QVBoxLayout(self._panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.addWidget(self._scroll)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._bar)
        layout.addWidget(self._panel)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def add_page(self, page: QWidget, title: str) -> None:
        page.setMinimumWidth(0)
        self._stack.addWidget(page)
        self._bar.addTab(title)

    def attach(self, host: QWidget) -> None:
        self._host = host
        self._place_panel()

    def count(self) -> int:
        return self._bar.count()

    def tabText(self, index: int) -> str:
        return self._bar.tabText(index)

    def currentIndex(self) -> int:
        return self._bar.currentIndex()

    def setCurrentIndex(self, index: int) -> None:
        """Switch pages without toggling the panel. A tab click is what opens and closes it."""
        self._bar.setCurrentIndex(index)
        self._stack.setCurrentIndex(index)
        self._place_panel()

    def widget(self, index: int) -> QWidget | None:
        return self._stack.widget(index)

    def tabBar(self) -> QTabBar:
        return self._bar

    def remember_open_tab(self) -> None:
        self._shown = self.currentIndex()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_panel()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._place_panel()

    def _on_tab_clicked(self, index: int) -> None:
        if index < 0:
            return
        self._open = not (index == self._shown and self._open)
        self._shown = index
        self._stack.setCurrentIndex(index)
        self._place_panel()

    def _place_panel(self) -> None:
        if self._placing:
            return
        self._placing = True
        try:
            self._place_panel_now()
        finally:
            self._placing = False

    def _place_panel_now(self) -> None:
        bar_h = max(self._bar.sizeHint().height(), self._bar.height(), 1)
        if not self._open:
            self._panel.hide()
            self._panel.setFixedHeight(0)
            self.setFixedHeight(bar_h)
            self._fit_page_scroll()
            return
        width = self.width()
        if width < 40 and self._host is not None:
            width = self._host.width() - 8
        if width < 40:
            return
        height = self._uniform_height(width)
        host = self._host
        if host is not None and host.height() > bar_h + 200:
            # Keep a strip of the board visible under the ribbon.
            height = min(height, max(120, host.height() - bar_h - 160))
        if self._panel.isVisible() and self._panel.height() == height and self.height() == bar_h + height:
            self._fit_page_scroll()
            return
        self._panel.setFixedHeight(height)
        self._panel.show()
        self.setFixedHeight(bar_h + height)
        self._fit_page_scroll()

    def _fit_page_scroll(self) -> None:
        """Let a tall Place page scroll inside the shared ribbon. Shorter tabs do not.

        The stack reports the tallest page as its size hint. A short tab is clamped
        to the ribbon so that hint does not grow a scrollbar. Place is left at its
        own height when that is taller than the ribbon.
        """
        if not self._open or self._panel.isHidden():
            if self._stack.minimumHeight() != 0:
                self._stack.setMinimumHeight(0)
            if self._stack.maximumHeight() != _QWIDGETSIZE_MAX:
                self._stack.setMaximumHeight(_QWIDGETSIZE_MAX)
            return
        view_w = self._scroll.viewport().width()
        if view_w < 40:
            view_w = max(1, self.width() - 24)
        if view_w < 40:
            return
        content = _content_height(self._stack.currentWidget(), view_w, every_page=False)
        view_h = self._scroll.viewport().height()
        if view_h < 20:
            view_h = max(0, self._panel.height() - 2 * self._panel.frameWidth() - 2)
        if content > view_h + 2:
            if self._stack.maximumHeight() != _QWIDGETSIZE_MAX:
                self._stack.setMaximumHeight(_QWIDGETSIZE_MAX)
            if self._stack.minimumHeight() != content:
                self._stack.setMinimumHeight(content)
            return
        if self._stack.minimumHeight() != 0:
            self._stack.setMinimumHeight(0)
        cap = max(view_h, 1)
        if self._stack.maximumHeight() != cap:
            self._stack.setMaximumHeight(cap)

    def _uniform_height(self, width: int) -> int:
        """One height for every tab, from the tallest tab other than Place.

        Place holds the tool pages. That page scrolls inside the panel, so it
        does not leave an empty band under the other tabs.
        """
        frame = self._panel.frameWidth()
        margins = self._panel.layout().contentsMargins()
        inner = max(1, width - margins.left() - margins.right() - 2 * frame)
        tallest = self._bar.height()
        for index in range(self._stack.count()):
            if self._bar.tabText(index) == "Place":
                continue
            page = self._stack.widget(index)
            if page is not None:
                page.ensurePolished()
            tallest = max(tallest, _content_height(page, inner, every_page=True))
        return tallest + margins.top() + margins.bottom() + 2 * frame + 8

    def sizeHint(self) -> QSize:
        bar = self._bar.sizeHint()
        extra = self._panel.height() if self._open and not self._panel.isHidden() else 0
        return QSize(max(bar.width(), 1), max(bar.height(), 1) + max(extra, 0))

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()
