"""Run tab: crop region, the run buttons, and the settings both runs share."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ..flow_layout import FlowHost
from ..info_tip import info_button, with_info
from .layout_helpers import _beside_layout, _fit, _flow_field, _flow_item, _labeled, _row_button, _show_dialog
from .pdn_dialog import _pdn_dialog
from .s_dialog import _s_dialog


def _region_box(window) -> QWidget:
    """Crop controls share one parent so the two radios stay exclusive."""
    host = QWidget()
    host.setMinimumWidth(0)
    outer = QVBoxLayout(host)
    outer.setContentsMargins(0, 0, 0, 0)
    radios = QWidget()
    radios.setMinimumWidth(0)
    row = QHBoxLayout(radios)
    row.setContentsMargins(0, 0, 0, 0)
    row.addLayout(_beside_layout(window.mode_crop, info_button(
        "Crop",
        "The mesh is the rectangle you draw on Place, plus the margin, plus an air border. "
        "This is the usual way to keep a run small. Auto crop sets that rectangle from the port nets. "
        "The S-parameter run and the PDN field run use this same region.",
    )))
    row.addLayout(_beside_layout(window.mode_outline, info_button(
        "Whole outline",
        "Meshes the whole board outline. With no rectangle and no checked nets, crop mode does this too.",
    )))
    outer.addWidget(radios)
    outer.addWidget(_labeled("Margin", with_info(
        window.margin,
        "Margin",
        "Extra board kept around the crop, clipped to the outline. "
        "It holds the ground plane and dielectric next to the trace. "
        "The absorbing boundary sits farther out than this.",
    )))
    auto = QPushButton("Auto crop")
    auto.clicked.connect(window._auto_crop)
    outer.addWidget(_row_button(auto, info_button(
        "Auto crop",
        "Sets the crop to the copper of the nets you placed ports on, plus the margin. "
        "Each port's reference net is left out of the box, because its pour is the whole board. That pour is still kept inside the box. "
        "With no ports, the checked nets are used. A port on another part of the board widens the box. "
        "Other copper inside the box stays.",
    )), 0, Qt.AlignmentFlag.AlignLeft)
    return host


def _run_page(window) -> QWidget:
    window._s_dialog = _s_dialog(window)
    window._pdn_dialog = _pdn_dialog(window)
    page = QWidget()
    page.setMinimumWidth(0)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(6, 6, 6, 6)
    layout.addWidget(_region_box(window))
    buttons = FlowHost()
    s_open = QPushButton("S parameters…")
    s_open.clicked.connect(lambda: _show_dialog(window._s_dialog))
    pdn_open = QPushButton("PDN…")
    pdn_open.clicked.connect(lambda: _show_dialog(window._pdn_dialog))
    results = QPushButton("Results")
    results.setCheckable(True)
    results.setChecked(True)
    results.clicked.connect(lambda checked=False: window._toggle_results_panel(bool(checked)))
    window._results_button = results
    buttons.layout().addWidget(s_open)
    buttons.layout().addWidget(pdn_open)
    buttons.layout().addWidget(window.cancel_btn)
    buttons.layout().addWidget(_row_button(results, info_button(
        "Results",
        "Shows or hides the plots on the left of the board. Hiding them leaves the curves loaded.",
    )))
    layout.addWidget(buttons)
    shared = FlowHost()
    shared.layout().addWidget(_flow_field("Energy", with_info(
        window.end_criteria,
        "Energy limit",
        "The PDN field run stops when the energy left in the volume has fallen by this factor. "
        "A larger number (1e-3) stops sooner and cuts off late reflections. 1e-4 keeps the tail. "
        "S-parameter runs do not use it: they stop when S has converged.",
    )))
    shared.layout().addWidget(_flow_field("Max timesteps", with_info(
        window.nr_ts,
        "Max timesteps",
        "Hard cap on steps. Lowering it does not make a step faster. "
        "An S-parameter run that hits it before S converges, and before the tail fit agrees, is marked as not converged, and the log names the band still moving. "
        "The S-parameter run and the PDN field run share this.",
    )))
    shared.layout().addWidget(_flow_field("Threads", with_info(
        window.threads,
        "Threads",
        "auto uses every core for the timestep loop. The loop often levels off around 4–8 cores. "
        "The mesh and the result stay the same. Both runs share this.",
    )))
    shared.layout().addWidget(_flow_field("Boundary", with_info(
        window.boundary,
        "Boundary",
        "MUR is two air cells on each side of the board. PML is eight absorber cells plus those two air cells. "
        "The S-parameter default is MUR, which shortens the air box. The PDN field run uses PML.",
    )))
    shared.layout().addWidget(_flow_item(with_info(
        window.signal_only,
        "Port nets",
        "With no nets checked, the S-parameter run keeps the nets you placed ports on and each port's reference. "
        "Reference vias farther than 1.5 mm from that signal copper are left out, which keeps stitching vias off the copper lattice. "
        "With no rectangle, the region follows the port nets plus the margin. Nets you check are kept. "
        "The PDN run uses the power net and its reference.",
    )))
    layout.addWidget(shared)
    layout.addWidget(_fit(
        "Crop and whole outline apply to both runs. Draw the rectangle on Place. "
        "An S-parameter run stops when every S entry has settled within 1%. "
        "If that has not happened and two fits of the decaying tail agree within 1%, the run stops sooner and the fit continues the record. "
        "A record that already settled is kept as simulated. "
        "Boundary and Port nets apply to S parameters. The PDN field run keeps PML, the energy limit, and the typed step cap. "
        "For an antenna, use Boundary PML: MUR reflects some of the radiated wave back, and S then takes longer to settle. "
        "Copper is always lossy foil at the stackup thickness and the Conductivity on the PDN window. "
        "S parameters… and PDN… open the settings for that run. Cancel is in that window and on this tab."
    ))
    layout.addStretch(1)
    return page
