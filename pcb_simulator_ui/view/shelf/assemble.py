"""Put the shelf, the board, the results, and the layer list into the window."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QSizePolicy, QSplitter, QVBoxLayout, QWidget

from .board_tab import _board_page
from .components import _components_page
from .file_tab import _file_page
from .pdn_fields import _add_pdn_fields
from .place_tab import _place_page
from .ribbon import _Shelf
from .run_tab import _run_page
from .settings_tab import _settings_page
from .view_tab import _view_page


def assemble_shelf(window) -> None:
    """Build the shelf from controls the window already created, plus the PDN fields."""
    _add_pdn_fields(window)
    place = _place_page(window)

    shelf = _Shelf()
    shelf.add_page(_file_page(window), "File")
    shelf.add_page(place, "Place")
    shelf.add_page(_components_page(window), "Components")
    shelf.add_page(_view_page(window), "View")
    shelf.add_page(_board_page(window), "Board")
    shelf.add_page(_run_page(window), "Run")
    shelf.add_page(_settings_page(window), "Settings")
    for index in range(shelf.count()):
        if shelf.tabText(index) == "Place":
            shelf.setCurrentIndex(index)
    shelf.remember_open_tab()
    window._shelf = shelf

    window.view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    window.results.setMinimumWidth(200)
    window.results.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    layers = _layers_side(window)
    window._layers_panel = layers
    splitter = QSplitter()
    splitter.addWidget(window.results)
    splitter.addWidget(window.view)
    splitter.addWidget(layers)
    splitter.setStretchFactor(0, 1)
    splitter.setStretchFactor(1, 3)
    splitter.setStretchFactor(2, 0)
    splitter.setChildrenCollapsible(False)
    splitter.splitterMoved.connect(window._on_splitter_moved)
    window._splitter = splitter

    central = QWidget()
    outer = QVBoxLayout(central)
    outer.setContentsMargins(4, 0, 4, 0)
    outer.setSpacing(2)
    outer.addWidget(shelf)
    outer.addWidget(splitter, 1)
    window.setCentralWidget(central)
    shelf.attach(central)
    window._place_stack.currentChanged.connect(lambda _index: shelf._place_panel())
    window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, window._log_dock())
    window._select_tool("navigate")


def _layers_side(window) -> QWidget:
    """Layer checks beside the board. Shown until View → Layers is turned off."""
    panel = QWidget()
    panel.setObjectName("layersSide")
    panel.setMinimumWidth(160)
    outer = QVBoxLayout(panel)
    outer.setContentsMargins(8, 8, 8, 8)
    outer.setSpacing(4)
    title = QLabel("Layers")
    outer.addWidget(title)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    host = QWidget()
    host.setMinimumWidth(0)
    window.layer_box = QVBoxLayout(host)
    window.layer_box.setContentsMargins(0, 0, 0, 0)
    scroll.setWidget(host)
    outer.addWidget(scroll, 1)
    return panel
