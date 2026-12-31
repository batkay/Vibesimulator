"""Port choice, Display Z0, εeff, and the Sij check list."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..info_tip import info_button
from pcb_simulator.board.defaults import DEFAULT_EPS_R
from pcb_simulator.calc.network import renormalize
from pcb_simulator.calc.s_parameters import curve_label
from pcb_simulator.calc.tdr import default_eps_eff


class CurveListMixin:
    """Which port or pair is plotted, which curves are checked, and the network at the display Z0."""

    def _build_si_controls(self) -> None:
        self.port = QComboBox()
        self.port.currentIndexChanged.connect(self._on_port_changed)
        self.z0 = QDoubleSpinBox()
        self.z0.setRange(1.0, 500.0)
        self.z0.setDecimals(1)
        self.z0.setValue(50.0)
        self.z0.setSuffix(" Ω")
        self.z0.setToolTip(
            "Display reference for the single-ended plots. Differential curves use twice this value. "
            "Changing it renormalizes the plots and does not rerun the field solver."
        )
        self.z0.valueChanged.connect(self._on_z0)
        self.eps = QDoubleSpinBox()
        self.eps.setRange(1.0, 30.0)
        self.eps.setDecimals(3)
        self.eps.setValue(default_eps_eff(DEFAULT_EPS_R))
        self.eps.setToolTip(
            "Effective permittivity for the TDR distance axis and for the mark on the board. "
            "Both are a constant-velocity estimate. Hover a TDR sample to put that distance on the trace."
        )
        self.eps.valueChanged.connect(self._on_eps)
        port_row = QHBoxLayout()
        port_row.addWidget(QLabel("Port"))
        port_row.addWidget(self.port, 1)
        scale_row = QVBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.setSpacing(2)
        z_row = QHBoxLayout()
        z_row.setContentsMargins(0, 0, 0, 0)
        z_row.setSpacing(2)
        z_row.addWidget(QLabel("Display Z0"))
        z_row.addWidget(self.z0, 1)
        z_row.addWidget(
            info_button(
                "Display Z0",
                "Redraws the plots from the saved S matrix. Differential curves use twice this value. "
                "It does not rerun the solver.",
            )
        )
        e_row = QHBoxLayout()
        e_row.setContentsMargins(0, 0, 0, 0)
        e_row.setSpacing(2)
        e_row.addWidget(QLabel("εeff"))
        e_row.addWidget(self.eps, 1)
        e_row.addWidget(
            info_button(
                "εeff",
                "Scales the TDR distance axis only. Ohms and S stay as simulated.",
            )
        )
        scale_row.addLayout(z_row)
        scale_row.addLayout(e_row)
        self.terms = QListWidget()
        self.terms.setObjectName("termList")
        self.terms.setMinimumHeight(36)
        self.terms.setMaximumHeight(72)
        self.terms.setMinimumWidth(0)
        self.terms.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.terms.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.terms.itemChanged.connect(self._on_term)
        term_row = QHBoxLayout()
        term_row.setContentsMargins(0, 0, 0, 0)
        all_btn = QPushButton("All")
        all_btn.setToolTip("Show every S parameter.")
        all_btn.clicked.connect(self._check_all)
        refl_btn = QPushButton("Reflections")
        refl_btn.setToolTip("Show S11, S22, and the other reflections.")
        refl_btn.clicked.connect(self._check_reflections)
        csv_btn = QPushButton("CSV")
        csv_btn.setToolTip("Save every S, Z, TDR, and port waveform.")
        csv_btn.clicked.connect(self.export_csv_requested.emit)
        term_row.addWidget(all_btn)
        term_row.addWidget(refl_btn)
        term_row.addWidget(csv_btn)
        term_row.addWidget(
            info_button(
                "Curves",
                "S11 is the reflection at port 1. S21 is the wave leaving port 2 when port 1 is driven. "
                "Reflections start checked. All turns the rest on. Nothing here reruns the solver. "
                "CSV writes every S, Z, TDR, and port waveform.",
            )
        )
        term_row.addStretch(1)
        self._si_controls = QWidget()
        si_layout = QVBoxLayout(self._si_controls)
        si_layout.setContentsMargins(0, 0, 0, 0)
        si_layout.addLayout(port_row)
        si_layout.addLayout(scale_row)
        si_layout.addWidget(self.terms)
        si_layout.addLayout(term_row)

    def _rebuild_choices(self) -> None:
        previous = self.port.currentData()
        self.port.blockSignals(True)
        self.port.clear()
        if self._names:
            for index, name in enumerate(self._names):
                self.port.addItem(name, ("se", index))
        elif not self._pairs:
            self.port.addItem("P1", ("se", 0))
        for index, pair in enumerate(self._pairs):
            self.port.addItem(f"{pair.name}  {pair.positive}/{pair.negative}", ("diff", index))
        if previous is not None:
            for index in range(self.port.count()):
                if self.port.itemData(index) == previous:
                    self.port.setCurrentIndex(index)
                    break
        self.port.blockSignals(False)

    def _current_choice(self) -> tuple[str, int]:
        data = self.port.currentData()
        if isinstance(data, tuple) and len(data) == 2:
            return str(data[0]), int(data[1])
        return "se", max(self.port.currentIndex(), 0)

    def _resolved_pair(self, index: int):
        if index < 0 or index >= len(self._pairs):
            return None
        pair = self._pairs[index]
        if pair.positive not in self._names or pair.negative not in self._names:
            return None
        return pair, self._names.index(pair.positive), self._names.index(pair.negative)

    def _on_port_changed(self, *_args) -> None:
        self._fill_terms()
        self.redraw()

    def _fill_terms(self) -> None:
        self.terms.blockSignals(True)
        self.terms.clear()
        kind, _which = self._current_choice()
        if self._raw is not None and kind == "diff":
            for key, text in (("Sdd", "Sdd  differential reflection"), ("Scc", "Scc  common-mode reflection")):
                self._add_term(text, key, key in self._show_diff)
        elif self._raw is not None:
            count = self._raw.s.shape[1]
            for j in range(count):
                for i in range(count):
                    self._add_term(curve_label(i, j, self._names), (i, j), (i, j) in self._show_s)
        self.terms.blockSignals(False)

    def _add_term(self, text: str, key, checked: bool) -> None:
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setData(Qt.UserRole, key)
        item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        if isinstance(key, tuple):
            into = self._names[key[0]] if key[0] < len(self._names) else f"P{key[0] + 1}"
            driven = self._names[key[1]] if key[1] < len(self._names) else f"P{key[1] + 1}"
            if key[0] == key[1]:
                item.setToolTip(f"S{key[0] + 1}{key[1] + 1} is the reflection at {into}.")
            else:
                item.setToolTip(f"S{key[0] + 1}{key[1] + 1} is the wave leaving {into} when {driven} is driven.")
        self.terms.addItem(item)

    def _on_term(self, item: QListWidgetItem) -> None:
        key = item.data(Qt.UserRole)
        checked = item.checkState() == Qt.Checked
        if isinstance(key, tuple):
            if checked:
                self._show_s.add((int(key[0]), int(key[1])))
            else:
                self._show_s.discard((int(key[0]), int(key[1])))
        elif checked:
            self._show_diff.add(str(key))
        else:
            self._show_diff.discard(str(key))
        self.redraw()

    def _check_all(self) -> None:
        kind, _which = self._current_choice()
        if kind == "diff":
            self._show_diff = {"Sdd", "Scc"}
        elif self._raw is not None:
            count = self._raw.s.shape[1]
            self._show_s = {(i, j) for i in range(count) for j in range(count)}
        self._fill_terms()
        self.redraw()

    def _check_reflections(self) -> None:
        kind, _which = self._current_choice()
        if kind == "diff":
            self._show_diff = {"Sdd"}
        elif self._raw is not None:
            count = self._raw.s.shape[1]
            self._show_s = {(i, i) for i in range(count)}
        self._fill_terms()
        self.redraw()

    def _want(self, i: int, j: int) -> bool:
        return (i, j) in self._show_s

    def _want_diff(self, name: str) -> bool:
        return name in self._show_diff

    def simulated_network(self):
        """Network at the port impedance the solver used. Touchstone export uses this."""
        return self._raw

    def simulated_tdr_network(self):
        return self._tdr_raw if self._tdr_raw is not None else self._raw

    def displayed_network(self):
        return self._at_display_z0(self._raw)

    def displayed_tdr_network(self):
        """The undamped network when the run saved one. Damping would bend the TDR."""
        return self._at_display_z0(self._tdr_raw if self._tdr_raw is not None else self._raw)

    def _at_display_z0(self, ntwk):
        if ntwk is None:
            return None
        target = float(self.z0.value())
        current = float(np.real(np.asarray(ntwk.z0).reshape(-1)[0]))
        if abs(target - current) < 1e-6:
            return ntwk
        return renormalize(ntwk, target)

    def _on_z0(self, _value: float) -> None:
        self.display_z0_changed.emit(float(self.z0.value()))
        self.redraw()

    def _on_eps(self, _value: float) -> None:
        self.eps_eff_changed.emit(float(self.eps.value()))
        if self.tabs.tabText(self.tabs.currentIndex()) == "TDR":
            self.redraw()
