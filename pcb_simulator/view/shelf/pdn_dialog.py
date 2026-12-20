"""PDN… window: conductivity, plating, pitch, power net, AC layers, and the field run."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from ..flow_layout import FlowHost
from ..info_tip import info_button, with_info
from .layout_helpers import _dialog, _fit, _flow_field


def _pdn_dialog(window) -> QDialog:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    fields = FlowHost()
    flow = fields.layout()
    flow.addWidget(_flow_field("Conductivity", with_info(
        window.conductivity,
        "Conductivity",
        "Siemens per metre for every copper cell. The default is 5.8e7, annealed copper. "
        "It is uniform, and there is no temperature rise.",
    )))
    flow.addWidget(_flow_field("Via plating", with_info(
        window.plating,
        "Via plating",
        "Plating thickness used for via resistance. The area is π × plating × (drill − plating), and the length is the distance between the sheets.",
    )))
    flow.addWidget(_flow_field("Grid pitch", with_info(
        window.pitch,
        "Grid pitch",
        "Cell size of the DC sheet grid, floored at 0.2 mm. A cell is metal when its square meets that net's copper, "
        "so a trace thinner than the pitch still occupies a cell. This is not the FDTD lattice.",
    )))
    flow.addWidget(_flow_field("Power net", with_info(
        window.power_net,
        "Power net",
        "The rail for the DC drop and the AC sweep. The return is the ground click. "
        "When more than one name looks like a rail, this stays blank until you choose.",
    )))
    flow.addWidget(_flow_field("AC power layer", with_info(
        window.ac_power,
        "AC power layer",
        "The AC sweep uses this one power layer. Auto picks the power layer with the most copper. Other layers stay in the DC drop only.",
    )))
    flow.addWidget(_flow_field("AC ground layer", with_info(
        window.ac_ground,
        "AC ground layer",
        "The AC sweep uses this one reference layer. Auto picks the reference layer nearest the power layer.",
    )))
    flow.addWidget(_flow_field("f max", with_info(
        window.pdn_f_max,
        "PDN f max",
        "Highest frequency of the field impedance. The curve starts at this value divided by the frequency points. "
        "It does not change the copper pitch. The S-parameter f max is separate.",
    )))
    flow.addWidget(_flow_field("Frequency points", with_info(
        window.pdn_n_freq,
        "PDN frequency points",
        "How many frequencies the field curve is sampled at. This does not add timesteps. "
        "The first point is f max divided by this count.",
    )))
    flow.addWidget(with_info(
        window.pdn_signal_mesh,
        "Signal mesh",
        "Runs the planes on the 0.2 mm signal mesh, with four cells through each dielectric and a 0.05 mm floor. "
        "Off uses the 1 mm plane mesh and two cells through each dielectric. "
        "The signal mesh on a full pour is a long run. One load is one full solve.",
    ))
    layout.addWidget(fields)
    layout.addWidget(_fit(
        "The drop table is the sheet solve at 0 Hz. The impedance curve is an openEMS run of the same copper. "
        "Energy limit, max timesteps, and threads are on the Run tab. "
        "The voltage stays on the VRM clicks. Vias use the drill radius. This does not delete the S-parameter results."
    ))
    layout.addWidget(info_button(
        "PDN",
        "Solves the DC drop on the sheet grid, then starts the field run when no S-parameter solve is active. "
        "The field curve starts one step above DC. Each load is its own excitation. "
        "A missing copper path names the load. Above about 200,000 nodes the sheet solve warns and stops.",
    ), 0, Qt.AlignmentFlag.AlignLeft)
    return _dialog(window, "PDN", body, window.pdn_btn, width=720)
