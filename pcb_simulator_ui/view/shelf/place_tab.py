"""Place tab: the tool row and one page per tool (port, VRM, load, part, crop)."""

from __future__ import annotations

from PySide6.QtWidgets import QButtonGroup, QPushButton, QStackedWidget, QVBoxLayout, QWidget

from ..flow_layout import FlowHost
from ..info_tip import info_button, note_with_info, with_info
from .layout_helpers import _fit, _flow_field, _note_page, _row_button


def _place_page(window) -> QWidget:
    """Tool row on top, then the page of the tool that is armed."""
    window._place_stack = QStackedWidget()
    for page in (
        _note_page(
            "Drag with the right button to pan. Scroll to zoom. "
            "Click a port or a measurement, then Delete removes it. Click copper to highlight its net."
        ),
        _port_page(window),
        _vrm_page(window),
        _load_page(window),
        _part_page(window),
        _note_page("Drag a rectangle on the board. Crop, whole outline, the margin, and Auto crop are on the Run tab."),
    ):
        window._place_stack.addWidget(page)

    place = QWidget()
    place.setMinimumWidth(0)
    place_layout = QVBoxLayout(place)
    place_layout.setContentsMargins(6, 6, 6, 6)
    place_layout.addWidget(_tool_row(window))
    place_layout.addWidget(window._place_stack)
    place_layout.addStretch(1)
    return place


def _tool_row(window) -> FlowHost:
    window._tool_group = QButtonGroup(window)
    window._tool_group.setExclusive(True)
    window._tool_buttons = {}
    host = FlowHost()
    flow = host.layout()
    for label, tool in (
        ("Pan / select", "navigate"),
        ("Port", "port"),
        ("VRM", "vrm"),
        ("Load", "load"),
        ("Part", "part"),
        ("Draw crop", "crop"),
    ):
        button = QPushButton(label)
        button.setCheckable(True)
        button.clicked.connect(lambda _checked=False, name=tool: window._set_tool(name))
        window._tool_group.addButton(button)
        window._tool_buttons[tool] = button
        flow.addWidget(button)
    clear = QPushButton("Clear crop")
    clear.setToolTip("Remove the crop rectangle. Crop and whole outline are on the Run tab.")
    clear.clicked.connect(window._clear_rect)
    flow.addWidget(clear)
    return host


def _port_page(window) -> QWidget:
    host = FlowHost()
    flow = host.layout()
    click = QPushButton("Click a pad")
    click.clicked.connect(lambda: window._set_tool("port"))
    flow.addWidget(_row_button(click, info_button(
        "Click a pad",
        "The first click places the port on that copper. The second click names the reference net for that port. "
        "If that net is already under the first click, the sheet stays there. Otherwise it runs toward the click. "
        "The sheet is 0.2 mm across, and narrower when a neighbor is closer than that. "
        "The list opens from Components.",
    )))
    two = QPushButton("Two clicks")
    two.clicked.connect(window._arm_two_click)
    flow.addWidget(_row_button(two, info_button(
        "Two clicks",
        "The first click places the port on that one net. The sheet is 0.2 mm across, and narrower when a neighbor is closer than that. "
        "The second click names the reference net. If that net is already under the first click, the sheet stays there. "
        "Otherwise it runs toward the click. It reaches that copper and no other net.",
    )))
    every = QPushButton("Port every pad")
    every.clicked.connect(window.port_every_pad)
    flow.addWidget(_row_button(every, info_button(
        "Port every pad",
        "Puts a vertical port on every pad that is not the reference net. "
        "That reference is the one from the last port you placed, or the board ground net before that. Each port is its own solve.",
    )))
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(note_with_info(
        _fit("The first click is the signal. The second click names the reference. Components lists the ports."),
        "Place a port",
        "The first click places the port on that copper. The second click names the reference net. "
        "Resistance, delete, and differential pairs open from the Components tab.",
    ))
    layout.addWidget(host)
    return page


def _vrm_page(window) -> QWidget:
    host = FlowHost()
    flow = host.layout()
    flow.addWidget(_flow_field("Voltage", with_info(
        window.vrm_v,
        "VRM voltage",
        "Held between the power click and the ground click. Type the margined output, not the name of the rail. "
        "The ground click is held at 0 V.",
    )))
    flow.addWidget(_flow_field("Series R", with_info(
        window.vrm_r,
        "VRM R",
        "Series resistance of the VRM in the AC sweep. Zero resistance and zero inductance is a short. The DC solve still holds the ideal voltage.",
    )))
    flow.addWidget(_flow_field("Series L", with_info(
        window.vrm_l,
        "VRM L",
        "Series inductance of the VRM in the AC sweep. It sets the slope of |Z| below the capacitor resonance.",
    )))
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(note_with_info(
        _fit("Click the power pad, then the ground pad. Type the voltage first, including margin."),
        "VRM",
        "Click the power pad, then the ground pad or ground copper, the same way a two-click port picks both ends. "
        "The voltage is held between those clicks. A second VRM replaces the first. The S-parameter run ignores it. "
        "The list opens from Components.",
    ))
    layout.addWidget(host)
    return page


def _load_page(window) -> QWidget:
    host = FlowHost()
    host.layout().addWidget(_flow_field("Current", with_info(
        window.load_i,
        "Load current",
        "DC current that leaves the power pad and returns at the ground click. A VRM alone has no current, so its drop is zero.",
    )))
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(note_with_info(
        _fit("Click the power pad, then the ground pad. The current returns at the second click."),
        "Load",
        "Click the pad where the current leaves, then the ground pad or ground copper. "
        "The two pads do not have to sit on top of each other. The S-parameter run ignores the load. "
        "The list opens from Components.",
    ))
    layout.addWidget(host)
    return page


def _part_page(window) -> QWidget:
    host = FlowHost()
    flow = host.layout()
    flow.addWidget(_flow_field("Name", window.part_name))
    flow.addWidget(_flow_field("R", with_info(
        window.part_r,
        "Part R",
        "Ohms. Zero leaves the resistor out. A capacitor's R is ESR and does not conduct at DC. A series resistor is R only.",
    )))
    flow.addWidget(_flow_field("L", with_info(
        window.part_l,
        "Part L",
        "Nanohenries. Zero leaves the inductor out. On a decap this is the mounting inductance.",
    )))
    flow.addWidget(_flow_field("C", with_info(
        window.part_c,
        "Part C",
        "Nanofarads. Zero leaves the capacitor out. A part with C is open at DC. "
        "The part does not add or remove copper, and a KiCad value string is not used.",
    )))
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(note_with_info(
        _fit("A two-pad footprint places across both pads in one click. Any other footprint takes two clicks."),
        "Part",
        "A two-pad footprint, such as R1 pads 1 and 2, places the part across those pads in one click. "
        "Anything else takes two clicks. Blank or zero leaves that element out. "
        "Where the pads are already joined by a pour, the part sits in parallel. The S-parameter run ignores it. "
        "The list opens from Components.",
    ))
    layout.addWidget(host)
    return page
