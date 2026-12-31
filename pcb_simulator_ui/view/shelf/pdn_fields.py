"""PDN editors the shelf creates on the window: VRM, load, part, and the PDN run fields."""

from __future__ import annotations

from PySide6.QtWidgets import QLineEdit, QPushButton

from ..widgets import flex_combo
from .layout_helpers import _flex_list, _spin


def _add_pdn_fields(window) -> None:
    window.vrm_v = _spin(0.0, 48.0, 3.3, 3, " V")
    window.vrm_r = _spin(0.0, 100.0, 0.0, 4, " Ω")
    window.vrm_l = _spin(0.0, 1000.0, 0.0, 3, " nH")
    window.vrm_list = _flex_list()
    window.load_i = _spin(0.0, 100.0, 0.1, 3, " A")
    window.load_list = _flex_list()
    window.part_name = QLineEdit()
    window.part_name.setPlaceholderText("name")
    window.part_name.setMinimumWidth(0)
    window.part_r = _spin(0.0, 1.0e7, 0.0, 3, " Ω")
    window.part_l = _spin(0.0, 1.0e6, 0.0, 3, " nH")
    window.part_c = _spin(0.0, 1.0e6, 0.0, 3, " nF")
    window.part_list = _flex_list()
    window.conductivity = QLineEdit("5.8e7")
    window.conductivity.setMinimumWidth(0)
    window.plating = _spin(0.001, 0.5, 0.025, 3, " mm")
    window.pitch = _spin(0.2, 5.0, 0.5, 2, " mm")
    window.power_net = window.reference.__class__()
    flex_combo(window.power_net)
    window.ac_power = window.reference.__class__()
    window.ac_ground = window.reference.__class__()
    flex_combo(window.ac_power)
    flex_combo(window.ac_ground)
    window.pdn_btn = QPushButton("PDN")
    window.pdn_btn.clicked.connect(window.run_pdn)
    window.vrm_v.valueChanged.connect(window._on_vrm_fields)
    window.vrm_r.valueChanged.connect(window._on_vrm_fields)
    window.vrm_l.valueChanged.connect(window._on_vrm_fields)
    window.load_i.valueChanged.connect(window._on_load_current)
    window.part_list.currentRowChanged.connect(window._on_part_selected)
    window.load_list.currentRowChanged.connect(window._on_load_selected)
