"""PDN tab: the DC drop table, the load choice, the overlay buttons, and the |Z| curve."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..info_tip import info_button


class PdnPageMixin:
    """Shows a PDN result. The board overlay itself is drawn by the window."""

    def _build_pdn_controls(self) -> None:
        self.pdn_table = QTableWidget(0, 4)
        self.pdn_table.setHorizontalHeaderLabels(["Load", "Loop mV", "Power mV", "Ground mV"])
        header = self.pdn_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(24)
        self.pdn_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pdn_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.pdn_table.setMinimumHeight(48)
        self.pdn_table.setMaximumHeight(96)
        self.pdn_table.setMinimumWidth(0)
        self.pdn_load = QComboBox()
        self.pdn_load.currentTextChanged.connect(self._on_pdn_load)
        self.pdn_terms = QListWidget()
        self.pdn_terms.setMinimumHeight(0)
        self.pdn_terms.setMaximumHeight(72)
        self.pdn_terms.setMinimumWidth(0)
        self.pdn_terms.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pdn_terms.itemChanged.connect(self._on_pdn_term)
        self.pdn_terms.hide()
        self._overlay_voltage = QPushButton("Voltage")
        self._overlay_voltage.setCheckable(True)
        self._overlay_voltage.clicked.connect(lambda: self._set_overlay("voltage"))
        self._overlay_density = QPushButton("Current density")
        self._overlay_density.setCheckable(True)
        self._overlay_density.clicked.connect(lambda: self._set_overlay("density"))
        self._overlay_off = QPushButton("Overlay off")
        self._overlay_off.setCheckable(True)
        self._overlay_off.setChecked(True)
        self._overlay_off.clicked.connect(lambda: self._set_overlay(""))
        pdn_csv = QPushButton("CSV")
        pdn_csv.setToolTip("Save the drop table and every impedance curve.")
        pdn_csv.clicked.connect(self.export_pdn_requested.emit)
        load_row = QHBoxLayout()
        load_row.addWidget(QLabel("Load"))
        load_row.addWidget(self.pdn_load, 1)
        curve_row = QHBoxLayout()
        curve_row.addWidget(pdn_csv)
        curve_row.addWidget(
            info_button(
                "PDN curves",
                "The curve is the field impedance, from the first FDTD frequency up to the PDN f max. "
                "The table is the sheet solve at 0 Hz, with the typed voltage held at the VRM clicks. "
                "CSV writes the sheet sweep and the field curve.",
            )
        )
        curve_row.addStretch(1)
        overlay_row = QHBoxLayout()
        overlay_row.addWidget(self._overlay_voltage)
        overlay_row.addWidget(self._overlay_density)
        overlay_row.addWidget(self._overlay_off)
        overlay_row.addWidget(
            info_button(
                "PDN overlay",
                "Voltage colors the power-net cells. Red is the lower voltage. "
                "Current density is |I| / (thickness × pitch) on each sheet resistor. "
                "The S-parameter plots are the other tabs.",
            )
        )
        overlay_row.addStretch(1)
        self._pdn_controls = QWidget()
        layout = QVBoxLayout(self._pdn_controls)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.pdn_table)
        layout.addLayout(load_row)
        layout.addWidget(self.pdn_terms)
        layout.addLayout(curve_row)
        layout.addLayout(overlay_row)

    def show_pdn(self, result, switch: bool = True) -> None:
        self._pdn = result
        self._show_pdn = set()
        if result.z_target is not None:
            self._show_pdn.add("target")
        self._fill_pdn_table()
        self._fill_pdn_terms()
        notes = list(result.warnings)
        if not result.ok and result.message:
            notes.insert(0, result.message)
        self._pdn_banner = " ".join(notes)
        if switch:
            for index in range(self.tabs.count()):
                if self.tabs.tabText(index) == "PDN":
                    self.tabs.setCurrentIndex(index)
                    break
            self._set_overlay("voltage")
        self.redraw()

    def _fill_pdn_table(self) -> None:
        drops = [] if self._pdn is None else self._pdn.drops
        self.pdn_table.setRowCount(len(drops))
        for row, drop in enumerate(drops):
            values = [
                str(drop["name"]),
                _mv(drop.get("loop_mv")),
                _mv(drop.get("power_mv")),
                _mv(drop.get("ground_mv")),
            ]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.pdn_table.setItem(row, column, item)
        names = list(self._pdn.impedance) if self._pdn is not None else []
        previous = self._pdn_load or (names[0] if names else "")
        self.pdn_load.blockSignals(True)
        self.pdn_load.clear()
        self.pdn_load.addItems(names)
        if previous in names:
            self.pdn_load.setCurrentText(previous)
        self._pdn_load = self.pdn_load.currentText()
        self.pdn_load.blockSignals(False)

    def _fill_pdn_terms(self) -> None:
        rows = []
        if self._pdn is not None and self._pdn.z_target is not None:
            rows.append(("target", "Target"))
        self.pdn_terms.blockSignals(True)
        self.pdn_terms.clear()
        for key, text in rows:
            item = QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setData(Qt.UserRole, key)
            item.setCheckState(Qt.Checked if key in self._show_pdn else Qt.Unchecked)
            self.pdn_terms.addItem(item)
        self.pdn_terms.blockSignals(False)
        self.pdn_terms.setVisible(bool(rows))

    def _on_pdn_load(self, name: str) -> None:
        self._pdn_load = name
        if self._tab_title() == "PDN":
            self.redraw()

    def _on_pdn_term(self, item: QListWidgetItem) -> None:
        key = str(item.data(Qt.UserRole))
        if item.checkState() == Qt.Checked:
            self._show_pdn.add(key)
        else:
            self._show_pdn.discard(key)
        if self._tab_title() == "PDN":
            self.redraw()

    def _set_overlay(self, mode: str) -> None:
        self._overlay_voltage.setChecked(mode == "voltage")
        self._overlay_density.setChecked(mode == "density")
        self._overlay_off.setChecked(mode == "")
        self.overlay_changed.emit(mode)

    def _draw_pdn(self) -> None:
        result = self._pdn
        self._engine(True)
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        field = None if result is None else result.field_impedance
        field_freq = np.asarray([] if result is None or result.field_freq_hz is None else result.field_freq_hz, dtype=float)
        if result is None or (field_freq.size == 0 and not (result.drops or [])):
            self._engine(False)
            ax.text(0.5, 0.5, "Run PDN to plot impedance and the DC drop.", ha="center", va="center")
            ax.set_axis_off()
            self.canvas.draw_idle()
            return
        name = self._pdn_load or (next(iter(field or result.impedance), ""))
        if field and name in field and field_freq.size:
            for line in ax.loglog(field_freq, np.maximum(np.abs(field[name]), 1e-12), label=name):
                line.set_gid("data")
        elif field_freq.size == 0:
            self._engine(False)
            ax.text(
                0.5,
                0.5,
                "The DC drop is in the table.\nThe impedance curve is the field run.",
                ha="center",
                va="center",
            )
            ax.set_axis_off()
            self.canvas.draw_idle()
            return
        if "target" in self._show_pdn and result.z_target is not None and result.z_target > 0:
            target = ax.axhline(result.z_target, color="#c45c26", linestyle="--", label="Target")
            target.set_gid("data")
        self._style_or_empty(ax, "Frequency (Hz)", "|Z| (ohm)")
        if ax.get_lines():
            ax.set_xscale("log")
            ax.set_yscale("log")
        self.canvas.draw_idle()


def _mv(value) -> str:
    if value is None:
        return "open"
    return f"{float(value):.3f}"
