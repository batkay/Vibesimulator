"""Every number and dropdown on the Run tab and in the S parameters / PDN windows.

A new run setting goes here: create the widget in ``_build_run_settings``, copy it
both ways in ``_fill_run_settings`` and ``_pull_run_settings``. The shelf lays it out
(``view/shelf``), ``project.py`` saves it, and ``sim/job`` writes it on the job.
"""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QPushButton, QSpinBox

from ..model.crop import CropSettings
from ..model.mesh import MeshSettings
from ..project import copper_mesh_step, Project
from ..view.widgets import flex_combo
from .numbers import positive_float


class RunSettingsMixin:
    """Every number and dropdown on the Run tab and in the S parameters / PDN windows."""

    def _build_run_settings(self) -> None:
        self.f_max = QDoubleSpinBox()
        self.f_max.setRange(0.05, 80.0)
        self.f_max.setDecimals(3)
        self.f_max.setValue(5.0)
        self.f_max.setSuffix(" GHz")
        self.f_max.setToolTip(
            "Highest frequency of the Gaussian source (−20 dB) and of the plots. "
            "The TDR 10–90% edge scales as 1 / f max: about 0.23 ns at 5 GHz on the ohms plot. "
            "The mesh does not change. Open space stays at a tenth of a wavelength at 5 GHz. "
            "tanδ on the stackup is the value at 10 GHz. The field solve uses Debye poles for it when this openEMS has that updater."
        )
        self.f_max.valueChanged.connect(self._on_solver_fields)
        self.n_freq = QSpinBox()
        self.n_freq.setRange(11, 5001)
        self.n_freq.setValue(401)
        self.n_freq.setToolTip(
            "How many frequencies S is sampled at after the timestep loop. This barely changes the solve time. "
            "The TDR record is about this many periods of f max long, so fewer points hide a long line. "
            "The rise time follows f max."
        )
        self.n_freq.valueChanged.connect(self._on_solver_fields)
        self.end_criteria = QDoubleSpinBox()
        self.end_criteria.setRange(1e-8, 1e-1)
        self.end_criteria.setDecimals(6)
        self.end_criteria.setValue(1e-4)
        self.end_criteria.setToolTip(
            "Stop when the energy left in the volume has fallen by this factor. "
            "A larger number (1e-3) stops sooner and cuts off late reflections. 1e-4 keeps the tail."
        )
        self.end_criteria.valueChanged.connect(self._on_solver_fields)
        self.nr_ts = QSpinBox()
        self.nr_ts.setRange(1000, 5_000_000)
        self.nr_ts.setSingleStep(10000)
        self.nr_ts.setValue(1_000_000)
        self.nr_ts.setToolTip(
            "Hard cap on timesteps. Lowering it does not make a step faster. "
            "A run that hits the cap is marked as not decayed, and late reflections are missing. "
            "A finer mesh has a shorter timestep, so the same cap covers less time. "
            "Crossing can stop the S-parameter run sooner. This number stays the ceiling."
        )
        self.nr_ts.valueChanged.connect(self._on_solver_fields)
        self.copper_mesh = QComboBox()
        self.copper_mesh.addItem("Fine 0.1 mm", 4)
        self.copper_mesh.addItem("Standard 0.2 mm", 2)
        self.copper_mesh.addItem("Coarse 0.4 mm", 1)
        self.copper_mesh.setCurrentIndex(self.copper_mesh.findData(2))
        flex_combo(self.copper_mesh)
        self.copper_mesh.currentIndexChanged.connect(self._on_solver_fields)
        self.pdn_f_max = QDoubleSpinBox()
        self.pdn_f_max.setRange(0.05, 80.0)
        self.pdn_f_max.setDecimals(3)
        self.pdn_f_max.setValue(1.0)
        self.pdn_f_max.setSuffix(" GHz")
        self.pdn_f_max.valueChanged.connect(self._on_solver_fields)
        self.pdn_n_freq = QSpinBox()
        self.pdn_n_freq.setRange(11, 5001)
        self.pdn_n_freq.setValue(201)
        self.pdn_n_freq.valueChanged.connect(self._on_solver_fields)
        self.pdn_signal_mesh = QCheckBox("Signal mesh")
        self.pdn_signal_mesh.toggled.connect(self._on_solver_fields)
        self.threads = QSpinBox()
        self.threads.setRange(0, 128)
        self.threads.setSpecialValueText("auto")
        self.threads.setToolTip(
            "auto uses every core for the timestep loop. The loop often levels off around 4–8 cores. "
            "The mesh and the result stay the same."
        )
        self.threads.valueChanged.connect(self._on_solver_fields)
        self.boundary = QComboBox()
        self.boundary.addItem("MUR", "mur")
        self.boundary.addItem("PML", "pml")
        flex_combo(self.boundary)
        self.boundary.currentIndexChanged.connect(self._on_solver_fields)
        self.stop_mode = QComboBox()
        self.stop_mode.addItem("Energy", "energy")
        self.stop_mode.addItem("Tail fit", "tail")
        self.stop_mode.addItem("Crossing", "crossing")
        self.stop_mode.setCurrentIndex(self.stop_mode.findData("crossing"))
        flex_combo(self.stop_mode)
        self.stop_mode.currentIndexChanged.connect(self._on_solver_fields)
        self.signal_only = QCheckBox("Port nets")
        self.signal_only.setChecked(True)
        self.signal_only.toggled.connect(self._on_signal_only)
        self.run_btn = QPushButton("S parameters")
        self.run_btn.clicked.connect(self.run_simulation)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_simulation)
        self._extra_cancels: list[QPushButton] = []

    def _fill_run_settings(self, project: Project) -> None:
        self.f_max.setValue(project.f_max_hz / 1e9)
        self.n_freq.setValue(project.n_freq)
        self.end_criteria.setValue(project.end_criteria)
        self.nr_ts.setValue(project.nr_ts)
        self.copper_mesh.setCurrentIndex(self.copper_mesh.findData(copper_mesh_step(project.cells_per_feature)))
        self.pdn_f_max.setValue(project.pdn_f_max_hz / 1e9)
        self.pdn_n_freq.setValue(project.pdn_n_freq)
        self.pdn_signal_mesh.setChecked(bool(project.pdn_signal_mesh))
        self.threads.setValue(0 if not project.threads else int(project.threads))
        boundary = self.boundary.findData(project.boundary)
        self.boundary.setCurrentIndex(boundary if boundary >= 0 else 0)
        stop = self.stop_mode.findData(project.stop)
        self.stop_mode.setCurrentIndex(stop if stop >= 0 else self.stop_mode.findData("crossing"))
        self.signal_only.setChecked(bool(project.signal_only))
        self.conductivity.setText(f"{project.conductivity:.6g}")
        self.plating.setValue(project.plating_mm)
        self.pitch.setValue(max(0.2, float(project.pitch_mm)))

    def _pull_run_settings(self, project: Project) -> None:
        project.f_max_hz = float(self.f_max.value()) * 1e9
        project.n_freq = int(self.n_freq.value())
        project.end_criteria = float(self.end_criteria.value())
        project.nr_ts = int(self.nr_ts.value())
        project.cells_per_feature = int(self.copper_mesh.currentData() or 2)
        project.pdn_f_max_hz = float(self.pdn_f_max.value()) * 1e9
        project.pdn_n_freq = int(self.pdn_n_freq.value())
        project.pdn_signal_mesh = self.pdn_signal_mesh.isChecked()
        project.threads = None if self.threads.value() == 0 else int(self.threads.value())
        project.boundary = str(self.boundary.currentData() or "mur")
        project.stop = str(self.stop_mode.currentData() or "crossing")
        project.signal_only = self.signal_only.isChecked()
        project.conductivity = positive_float(self.conductivity.text(), project.conductivity)
        project.plating_mm = float(self.plating.value())
        project.pitch_mm = float(self.pitch.value())
        project.power_net = self.power_net.currentText()
        project.ac_power_layer = str(self.ac_power.currentData() or "")
        project.ac_ground_layer = str(self.ac_ground.currentData() or "")

    def _on_solver_fields(self, *_args) -> None:
        if self._filling:
            return
        self._pull_widgets()
        self._refresh_save_status()

    def _crop(self) -> CropSettings:
        self._pull_widgets()
        return self.project.crop_settings()

    def _mesh_settings(self) -> MeshSettings:
        self._pull_widgets()
        return self.project.mesh_settings()
