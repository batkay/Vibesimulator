"""VRM, load, and part lists and their value fields."""

from __future__ import annotations

from .numbers import blank_zero


def _terminal_where(item) -> str:
    power = f"{item.footprint}.{item.pad}  " if item.footprint else ""
    if item.gx is None:
        return power
    ground = f"{item.g_footprint}.{item.g_pad}" if item.g_footprint else f"{item.gx:.2f},{item.gy:.2f}"
    return f"{power}→ {ground}  "


class PdnFieldsMixin:
    """VRM, load, and part lists and their value fields."""

    def _connect_pdn_settings(self) -> None:
        """PDN fields the shelf creates on the Components and PDN windows."""
        self.part_r.valueChanged.connect(self._on_part_fields)
        self.part_l.valueChanged.connect(self._on_part_fields)
        self.part_c.valueChanged.connect(self._on_part_fields)
        self.part_name.editingFinished.connect(self._on_part_fields)
        self.conductivity.editingFinished.connect(self._on_solver_fields)
        self.plating.valueChanged.connect(self._on_solver_fields)
        self.pitch.valueChanged.connect(self._on_solver_fields)
        self.power_net.currentTextChanged.connect(self._on_solver_fields)
        self.ac_power.currentIndexChanged.connect(self._on_solver_fields)
        self.ac_ground.currentIndexChanged.connect(self._on_solver_fields)

    def _rebuild_ac_layers(self) -> None:
        names = self.board.copper_names_top_to_bottom() if self.board else []
        for combo, saved in (
            (self.ac_power, self.project.ac_power_layer),
            (self.ac_ground, self.project.ac_ground_layer),
        ):
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("Auto", "")
            for name in names:
                combo.addItem(name, name)
            index = combo.findData(saved)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)

    def _refresh_pdn_lists(self) -> None:
        load_row = self.load_list.currentRow()
        part_row = self.part_list.currentRow()
        self.vrm_list.clear()
        if self.project.vrm is not None:
            vrm = self.project.vrm
            self.vrm_list.addItem(
                f"{vrm.name}  {_terminal_where(vrm)}{vrm.net}  {vrm.volts:g} V  {vrm.r_ohm:g} Ω  {vrm.l_nh:g} nH"
            )
        self.load_list.blockSignals(True)
        self.load_list.clear()
        for load in self.project.loads:
            self.load_list.addItem(f"{load.name}  {_terminal_where(load)}{load.net}  {load.amps:g} A")
        if 0 <= load_row < self.load_list.count():
            self.load_list.setCurrentRow(load_row)
        self.load_list.blockSignals(False)
        self.part_list.blockSignals(True)
        self.part_list.clear()
        for part in self.project.parts:
            bits = [part.name]
            if part.r_ohm:
                bits.append(f"{part.r_ohm:g} Ω")
            if part.l_nh:
                bits.append(f"{part.l_nh:g} nH")
            if part.c_nf:
                bits.append(f"{part.c_nf:g} nF")
            self.part_list.addItem("  ".join(bits))
        if 0 <= part_row < self.part_list.count():
            self.part_list.setCurrentRow(part_row)
        self.part_list.blockSignals(False)
        self.view.set_pdn(self.project.vrm, self.project.loads, self.project.parts)
        self._refresh_save_status()

    def _on_vrm_fields(self, *_args) -> None:
        if self._filling or self.project.vrm is None:
            return
        self.project.vrm.volts = float(self.vrm_v.value())
        self.project.vrm.r_ohm = float(self.vrm_r.value())
        self.project.vrm.l_nh = float(self.vrm_l.value())
        self._refresh_pdn_lists()

    def _on_load_selected(self, row: int) -> None:
        if self._filling or row < 0 or row >= len(self.project.loads):
            return
        self._filling = True
        self.load_i.setValue(self.project.loads[row].amps)
        self._filling = False

    def _on_load_current(self, value: float) -> None:
        if self._filling:
            return
        row = self.load_list.currentRow()
        if row < 0 or row >= len(self.project.loads):
            return
        self.project.loads[row].amps = float(value)
        self._refresh_pdn_lists()

    def _on_part_selected(self, row: int) -> None:
        if self._filling or row < 0 or row >= len(self.project.parts):
            return
        part = self.project.parts[row]
        self._filling = True
        self.part_name.setText(part.name)
        self.part_r.setValue(0.0 if part.r_ohm is None else part.r_ohm)
        self.part_l.setValue(0.0 if part.l_nh is None else part.l_nh)
        self.part_c.setValue(0.0 if part.c_nf is None else part.c_nf)
        self._filling = False

    def _on_part_fields(self, *_args) -> None:
        if self._filling:
            return
        row = self.part_list.currentRow()
        if row < 0 or row >= len(self.project.parts):
            return
        part = self.project.parts[row]
        typed = self.part_name.text().strip()
        if typed:
            part.name = typed
        part.r_ohm = blank_zero(self.part_r.value())
        part.l_nh = blank_zero(self.part_l.value())
        part.c_nf = blank_zero(self.part_c.value())
        self._refresh_pdn_lists()

    def _delete_vrm(self) -> None:
        self.project.vrm = None
        self._refresh_pdn_lists()
        self.statusBar().showMessage("Removed the VRM.")

    def _delete_load(self) -> None:
        row = self.load_list.currentRow()
        if row < 0 or row >= len(self.project.loads):
            return
        name = self.project.loads[row].name
        del self.project.loads[row]
        self._refresh_pdn_lists()
        self.statusBar().showMessage(f"Removed {name}.")

    def _delete_part(self) -> None:
        row = self.part_list.currentRow()
        if row < 0 or row >= len(self.project.parts):
            return
        name = self.project.parts[row].name
        del self.project.parts[row]
        self._refresh_pdn_lists()
        self.statusBar().showMessage(f"Removed {name}.")
