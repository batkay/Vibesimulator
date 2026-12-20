"""S parameters… window: f max, frequency points, copper mesh, preflight, Preview mesh."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFormLayout, QPushButton, QVBoxLayout, QWidget

from ..info_tip import info_button, with_info
from .layout_helpers import _dialog, _fit


def _s_dialog(window) -> QDialog:
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    solve = QFormLayout()
    solve.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
    solve.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    solve.addRow(_fit("f max"), with_info(
        window.f_max,
        "f max",
        "Highest frequency of the source and of the plots. The TDR rise scales as 1 / f max, "
        "so 10 GHz is about half the edge of 5 GHz. On the ohms plot the 10–90% time is about 0.23 ns at 5 GHz, "
        "about 20 mm on the distance axis at εeff 2.75. The v(t) tab shows the Gaussian source. "
        "Integrating that pulse gives a step of about 0.17 ns at 5 GHz. "
        "The launch edge stays a few samples wide at any f max, because the rise time shrinks along with the sample spacing. "
        "Samples along the rest of the trace get closer as f max goes up. "
        "The mesh does not change. Open space stays at a tenth of a wavelength at 5 GHz. "
        "tanδ on the stackup is the value at 10 GHz. The field solve uses Debye poles for it when this openEMS has that updater.",
    ))
    solve.addRow(_fit("Frequency points"), with_info(
        window.n_freq,
        "Frequency points",
        "How many frequencies S is sampled at after the timestep loop. This barely changes the solve time. "
        "The TDR record is about this count divided by f max long, so fewer points hide a long line. "
        "The rise time follows f max.",
    ))
    solve.addRow(_fit("Copper mesh"), with_info(
        window.copper_mesh,
        "Copper mesh",
        "The lattice every copper edge snaps to, most to least accurate. "
        "Fine is 0.1 mm, Standard is 0.2 mm (the default), Coarse is 0.4 mm. "
        "Width and gap can each be off by about half that pitch. "
        "Fine is a longer run: the cells are smaller and each timestep is shorter, so it is for a small crop. "
        "Open space stays at a tenth of a wavelength at 5 GHz.",
    ))
    layout.addLayout(solve)
    layout.addWidget(_fit(
        "The solver Python is on the Settings tab. openEMS is not bundled, and this app does not download it. "
        "Boundary, Stop, and Port nets are on the Run tab."
    ))
    layout.addWidget(window.preflight)
    preview = QPushButton("Preview mesh")
    preview.clicked.connect(window.preview_mesh)
    layout.addWidget(preview)
    layout.addWidget(info_button(
        "S parameters",
        "Runs the FDTD solve and fills the S matrix. Placed VRMs, loads, and parts are ignored. Ctrl+R starts this run.",
    ), 0, Qt.AlignmentFlag.AlignLeft)
    return _dialog(window, "S parameters", body, window.run_btn)
