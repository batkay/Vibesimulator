"""Components tab: one window each for ports, differential pairs, the VRM, loads, and parts."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QListWidget, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ..flow_layout import FlowHost
from ..info_tip import info_button, note_with_info, with_info
from .layout_helpers import _fit, _flow_field, _row_button, _show_side_dialog, _side_dialog
from .sizing import _QWIDGETSIZE_MAX


def _components_page(window) -> QWidget:
    """One button per placed kind. Each opens that list in its own window."""
    window._ports_dialog = _component_dialog(window, "Ports", _ports_body(window), 560, 480)
    window._pairs_dialog = _component_dialog(window, "Pairs", _pairs_body(window), 520, 400)
    window._vrm_dialog = _component_dialog(
        window, "VRM", _delete_list(window.vrm_list, "Delete VRM", window._delete_vrm), 480, 360
    )
    window._load_dialog = _component_dialog(
        window, "Load", _delete_list(window.load_list, "Delete load", window._delete_load), 480, 360
    )
    window._part_dialog = _component_dialog(
        window, "Part", _delete_list(window.part_list, "Delete part", window._delete_part), 480, 360
    )
    window._component_dialogs = (
        window._ports_dialog,
        window._pairs_dialog,
        window._vrm_dialog,
        window._load_dialog,
        window._part_dialog,
    )
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.addWidget(note_with_info(
        _fit("Each button opens the list of that component. Place still puts them on the board."),
        "Components",
        "Ports, differential pairs, the VRM, loads, and parts each open in their own window. "
        "Select a row to edit it. Delete removes that one. "
        "Voltage, current, and part values are typed on Place before the click.",
    ))
    buttons = FlowHost()
    for label, dialog, title, text in (
        (
            "Ports…",
            window._ports_dialog,
            "Port list",
            "Every port you placed. Select one to change its resistance or delete it. "
            "With none selected, Port R is the resistance of the next port.",
        ),
        (
            "Pairs…",
            window._pairs_dialog,
            "Pair list",
            "Differential pairs of two ports. Adding a pair uses the S matrix already computed and does not start a new solve.",
        ),
        (
            "VRM…",
            window._vrm_dialog,
            "VRM list",
            "The VRM you placed. Delete removes it. Voltage, series R, and series L are typed on Place.",
        ),
        (
            "Load…",
            window._load_dialog,
            "Load list",
            "Every load. Select one and its current shows on Place. Delete removes that load.",
        ),
        (
            "Part…",
            window._part_dialog,
            "Part list",
            "Every RLC part. Select one and its name, R, L, and C show on Place. Delete removes that part.",
        ),
    ):
        button = QPushButton(label)
        button.clicked.connect(lambda _checked=False, item=dialog: _show_side_dialog(item))
        buttons.layout().addWidget(_row_button(button, info_button(title, text)))
    layout.addWidget(buttons)
    layout.addStretch(1)
    return page


def _ports_body(window) -> QWidget:
    body = QWidget()
    body.setMinimumWidth(0)
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    fields = FlowHost()
    fields.layout().addWidget(_flow_field("Port R", with_info(
        window.port_r,
        "Port R",
        "Termination of the lumped port, the same role as a VNA or TDR. It is not the trace impedance. "
        "With a port selected, this changes that port. With none selected, the next port you place uses this value.",
    )))
    delete = QPushButton("Delete port")
    delete.clicked.connect(window._delete_port)
    fields.layout().addWidget(delete)
    layout.addWidget(fields)
    layout.addWidget(window.port_list, 1)
    return body


def _pairs_body(window) -> QWidget:
    body = QWidget()
    body.setMinimumWidth(0)
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    pairs = FlowHost()
    pairs.layout().addWidget(window.pair_pos)
    pairs.layout().addWidget(with_info(
        window.pair_neg,
        "Differential pair",
        "Positive leg, then negative leg. This uses the S matrix already computed and does not rerun the solver.",
    ))
    add_pair = QPushButton("Add pair")
    add_pair.setToolTip("Add the differential pair selected above. This does not rerun the solver.")
    add_pair.clicked.connect(window._on_add_pair)
    delete_pair = QPushButton("Delete pair")
    delete_pair.clicked.connect(window._delete_pair)
    pairs.layout().addWidget(add_pair)
    pairs.layout().addWidget(delete_pair)
    layout.addWidget(pairs)
    layout.addWidget(window.pair_list, 1)
    return body


def _delete_list(widget: QListWidget, label: str, slot) -> QWidget:
    body = QWidget()
    body.setMinimumWidth(0)
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    button = QPushButton(label)
    button.clicked.connect(slot)
    layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
    layout.addWidget(widget, 1)
    return body


def _component_dialog(window, title: str, body: QWidget, width: int, height: int) -> QDialog:
    for widget in body.findChildren(QListWidget):
        widget.setMinimumHeight(80)
        widget.setMaximumHeight(_QWIDGETSIZE_MAX)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    return _side_dialog(window, title, body, width, height)
