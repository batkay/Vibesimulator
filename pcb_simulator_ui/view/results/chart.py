"""The figure, its toolbar, and the pop-out chart window."""

from __future__ import annotations

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout


class _ChartWindow(QDialog):
    """Non-modal window that holds the chart until it is docked again."""

    def __init__(self, view: "ResultsView"):
        super().__init__(view)
        self._view = view
        self._closing = False
        self.setObjectName("chartWindow")
        self.setModal(False)
        self.setWindowTitle("Chart")
        self.setMinimumSize(640, 480)
        self.resize(900, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        self.host = QVBoxLayout()
        layout.addLayout(self.host, 1)

    def closeEvent(self, event) -> None:
        # The window close puts the chart back. hide() does not re-enter this.
        if not self._closing:
            self._closing = True
            try:
                self._view._dock_chart()
            finally:
                self._closing = False
        event.accept()


class ChartMixin:
    """Builds the canvas and toolbar, and moves them between the pane and their own window."""

    def _build_chart(self) -> None:
        self.figure = Figure(figsize=(5.2, 4.0), layout="none")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(160)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)
        self.canvas.mpl_connect("motion_notify_event", self._on_hover)
        self.canvas.mpl_connect("figure_leave_event", self._leave_hover)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("button_release_event", self._on_release)
        home = self.toolbar._actions.get("home")
        if home is not None:
            home.setToolTip("Restore the view from when this chart was drawn.")
        zoom = self.toolbar._actions.get("zoom")
        if zoom is not None:
            zoom.setToolTip(
                "Drag a rectangle on the chart to zoom in. The axes then fit the samples in that box. "
                "Home puts that view back. Right-drag zooms out while this button is on."
            )
        self._hook_toolbar_zoom()
        self._clear_points = QPushButton("Clear points")
        self._clear_points.setObjectName("clearPoints")
        self._clear_points.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._clear_points.setToolTip("Remove every point clicked onto this chart.")
        self._clear_points.clicked.connect(self._clear_pins)
        self.toolbar.addWidget(self._clear_points)
        self._pop_button = QPushButton("Pop out")
        self._pop_button.setObjectName("popChart")
        self._pop_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._pop_button.setToolTip("Open this chart in its own window. Dock, or close that window, puts it back.")
        self._pop_button.clicked.connect(self._toggle_chart)
        self._chart_bar = QHBoxLayout()
        self._chart_bar.setContentsMargins(0, 0, 0, 0)
        self._chart_bar.addWidget(self.toolbar, 1)
        self._chart_bar.addWidget(self._pop_button)
        self._chart_note = QLabel("The chart is in its own window.")
        self._chart_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._chart_note.setWordWrap(True)
        self._chart_note.hide()
        self._chart = _ChartWindow(self)

    def _toggle_chart(self, *_args) -> None:
        if self._popped:
            self._dock_chart()
        else:
            self._pop_chart()

    def _pop_chart(self) -> None:
        if self._popped:
            return
        self._popped = True
        self._chart.setWindowTitle(self._tab_title() or "Chart")
        self.layout().removeWidget(self.canvas)
        self._chart_bar.removeWidget(self.toolbar)
        self._chart.host.addWidget(self.toolbar)
        self._chart.host.addWidget(self.canvas, 1)
        self.toolbar.show()
        self.canvas.show()
        self._chart_note.show()
        self._pop_button.setText("Dock")
        self._pop_button.setToolTip("Put the chart back in the results pane.")
        self._chart.show()
        self._chart.raise_()
        self.canvas.draw_idle()

    def _dock_chart(self) -> None:
        chart = getattr(self, "_chart", None)
        if chart is None:
            return
        if not self._popped:
            chart.hide()
            return
        self._popped = False
        chart.host.removeWidget(self.toolbar)
        chart.host.removeWidget(self.canvas)
        self._chart_bar.insertWidget(0, self.toolbar, 1)
        layout = self.layout()
        note_at = layout.indexOf(self._chart_note)
        if note_at < 0:
            layout.addWidget(self.canvas, 1)
        else:
            layout.insertWidget(note_at, self.canvas, 1)
        self._chart_note.hide()
        self._pop_button.setText("Pop out")
        self._pop_button.setToolTip("Open this chart in its own window. Dock, or close that window, puts it back.")
        self.toolbar.show()
        self.canvas.show()
        chart.hide()
        self.canvas.draw_idle()
