"""The stackup table on the Board tab."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem

from pcb_simulator.board import assign_stackup_z
from pcb_simulator.calc.tdr import default_eps_eff
from pcb_simulator.project import stackup_payload
from .numbers import optional_float


class StackupMixin:
    """The stackup table on the Board tab."""

    def _rebuild_stack(self) -> None:
        self.stack_table.blockSignals(True)
        layers = self.board.stackup if self.board else []
        self.stack_table.setRowCount(len(layers))
        for row, layer in enumerate(layers):
            name = QTableWidgetItem(layer.name)
            name.setFlags(name.flags() & ~Qt.ItemIsEditable)
            kind = QTableWidgetItem(layer.kind)
            kind.setFlags(kind.flags() & ~Qt.ItemIsEditable)
            thickness = QTableWidgetItem(f"{layer.thickness_mm:.4g}")
            eps = QTableWidgetItem("" if layer.eps_r is None else f"{layer.eps_r:.4g}")
            tand = QTableWidgetItem("" if layer.loss_tangent is None else f"{layer.loss_tangent:.4g}")
            if layer.kind != "dielectric":
                eps.setFlags(eps.flags() & ~Qt.ItemIsEditable)
                tand.setFlags(tand.flags() & ~Qt.ItemIsEditable)
            self.stack_table.setItem(row, 0, name)
            self.stack_table.setItem(row, 1, kind)
            self.stack_table.setItem(row, 2, thickness)
            self.stack_table.setItem(row, 3, eps)
            self.stack_table.setItem(row, 4, tand)
        self.stack_table.blockSignals(False)

    def _on_stackup_edited(self, _item) -> None:
        if self._filling or self.board is None:
            return
        old = {layer.name: layer.z_mm for layer in self.board.stackup if layer.kind == "copper"}
        for row, layer in enumerate(self.board.stackup):
            thickness = self.stack_table.item(row, 2)
            eps = self.stack_table.item(row, 3)
            tand = self.stack_table.item(row, 4)
            if thickness and thickness.text().strip():
                try:
                    layer.thickness_mm = float(thickness.text())
                except ValueError:
                    pass
            if layer.kind == "dielectric":
                layer.eps_r = optional_float(eps.text() if eps else "")
                layer.loss_tangent = optional_float(tand.text() if tand else "")
        assign_stackup_z(self.board.stackup)
        self._retarget_port_z(old)
        self.project.stackup = stackup_payload(self.board.stackup)
        if self.project.eps_eff is None:
            self.results.eps.setValue(default_eps_eff(self.board.top_eps()))
        self.view.set_ports(self.project.ports)
        self._refresh_save_status()

    def _retarget_port_z(self, old_z: dict) -> None:
        mapping: dict[float, float] = {}
        for layer in self.board.stackup:
            if layer.kind != "copper" or layer.z_mm is None:
                continue
            previous = old_z.get(layer.name)
            if previous is not None:
                mapping[round(float(previous), 6)] = float(layer.z_mm)
        for port in self.project.ports:
            start = list(port.start)
            stop = list(port.stop)
            for corner in (start, stop):
                key = round(float(corner[2]), 6)
                if key in mapping:
                    corner[2] = mapping[key]
            port.start = (start[0], start[1], start[2])
            port.stop = (stop[0], stop[1], stop[2])
