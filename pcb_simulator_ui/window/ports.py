"""Lumped ports: the two-click tool, Port every pad, the list, and port R."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QListWidget

from pcb_simulator.model.ports import port_at_click, vertical_port_on_pad
from ..view.widgets import clip_list, flex_combo


class PortsMixin:
    """Lumped ports: the two-click tool, Port every pad, the list, and port R."""

    def _build_port_controls(self) -> None:
        self.port_r = QDoubleSpinBox()
        self.port_r.setRange(1.0, 500.0)
        self.port_r.setDecimals(1)
        self.port_r.setValue(50.0)
        self.port_r.setSuffix(" Ω")
        self.port_r.setToolTip(
            "Termination of the lumped port, the same role as a VNA or TDR impedance. "
            "It is not the trace impedance. A 40 Ω trace with a 50 Ω port shows a reflection "
            "in S11 and about 40 Ω on the TDR."
        )
        self.port_r.valueChanged.connect(self._on_port_r)
        self.port_list = QListWidget()
        self.port_list.currentRowChanged.connect(self._on_port_selected)
        clip_list(self.port_list)
        self.pair_pos = QComboBox()
        self.pair_neg = QComboBox()
        flex_combo(self.pair_pos)
        flex_combo(self.pair_neg)
        self.pair_list = QListWidget()
        clip_list(self.pair_list)

    def _rebuild_ports(self) -> None:
        row = self.port_list.currentRow()
        self.port_list.blockSignals(True)
        self.port_list.clear()
        for port in self.project.ports:
            net = port.net or "no net"
            ohms = f"{port.r_ohm:.1f} Ω"
            pad = f"{port.footprint}.{port.pad}" if port.footprint else ""
            if pad and port.reference_net:
                text = f"{port.name}   {pad}   {net} to {port.reference_net}   {ohms}"
            elif pad:
                text = f"{port.name}   {pad}   {net}   {ohms}"
            elif port.reference_net:
                text = f"{port.name}   {net} to {port.reference_net}   {ohms}"
            else:
                text = f"{port.name}   {net}   {ohms}"
            self.port_list.addItem(text)
        self.port_list.blockSignals(False)
        if 0 <= row < self.port_list.count():
            self.port_list.setCurrentRow(row)
        self._refresh_pair_widgets()

    def _on_pad_clicked(self, pad) -> None:
        tool = self.view._tool
        if tool in {"vrm", "load"}:
            layer = pad.layers[0] if pad.layers else ""
            self._click_supply(tool, float(pad.center[0]), float(pad.center[1]), layer, pad.net, pad.footprint, pad.name)
            return
        if tool == "part":
            self._place_part_from_pad(pad)
            return
        if tool == "port" or self.view._two_click_mode:
            return

    def _on_copper_clicked(self, x: float, y: float, layer: str) -> None:
        if self.view._tool in {"vrm", "load"}:
            self._click_supply(self.view._tool, x, y, layer, self.view.net_at(x, y))
            return
        if self.view._tool == "part":
            self._placement_failed("Click a pad.")
            return
        if self._two_click is None:
            self._placement_failed("Choose the port tool, then click the signal copper and its reference.")
            return
        if self._two_click == ("armed",):
            net = self.view.net_at(x, y)
            if not layer or not net:
                self.view._clear_port_preview()
                self._placement_failed("Click copper for the signal net.")
                return
            self._two_click = (x, y, layer)
            self.statusBar().showMessage(f"Port on {layer}, {net}. Click the reference net.")
            return
        x0, y0, layer0 = self._two_click
        port, reason = port_at_click(
            self.board,
            (x0, y0, layer0),
            (x, y, layer),
            self.project.ports,
            r_ohm=float(self.port_r.value()),
        )
        if port is None:
            self._placement_failed(reason)
            return
        self._two_click = ("armed",)
        self.view._clear_port_preview()
        self._label_port_pad(port, x0, y0)
        self._note_port_reference(port)
        self._add_port(port)

    def _label_port_pad(self, port, x: float, y: float) -> None:
        pad = self.view.pad_at(x, y)
        if pad is None or not pad.net or pad.net != port.net:
            return
        port.footprint = pad.footprint
        port.pad = pad.name

    def _reference_names(self) -> list[str]:
        names: list[str] = []
        if self.project.reference_net:
            names.append(self.project.reference_net)
        for port in self.project.ports:
            if port.reference_net and port.reference_net not in names:
                names.append(port.reference_net)
        return names

    def _pdn_ground_placed(self) -> bool:
        vrm = self.project.vrm
        if vrm is not None and vrm.gx is not None:
            return True
        return any(load.gx is not None for load in self.project.loads)

    def _return_locked(self) -> str:
        """The return a later ground click has to match. Empty until a click chooses one.

        A project that still says GND only because that is the default does not lock the click.
        """
        port_refs = [port.reference_net for port in self.project.ports if port.reference_net]
        if not port_refs and not self._pdn_ground_placed():
            return ""
        if self.project.reference_net and (self.project.reference_net in port_refs or self._pdn_ground_placed()):
            return self.project.reference_net
        return port_refs[0] if port_refs else self.project.reference_net

    def _note_port_reference(self, port) -> None:
        if self._pdn_ground_placed() or not port.reference_net:
            return
        self.project.reference_net = port.reference_net

    def port_every_pad(self) -> None:
        if self.board is None:
            return
        ref = self.project.reference_net
        if not ref:
            self._placement_failed("Place one port and click its reference first.")
            return
        added = 0
        for pad in self.board.pads:
            if not pad.net or pad.net == ref:
                continue
            if any(port.footprint == pad.footprint and port.pad == pad.name for port in self.project.ports):
                continue
            port = vertical_port_on_pad(
                self.board, pad, ref, self.project.ports, r_ohm=float(self.port_r.value())
            )
            if port is None:
                continue
            self.project.ports.append(port)
            added += 1
        self._rebuild_ports()
        self.view.set_ports(self.project.ports)
        self.statusBar().showMessage(f"Added {added} port{'s' if added != 1 else ''}.")

    def _add_port(self, port) -> None:
        self.project.ports.append(port)
        self._rebuild_ports()
        self.view.set_ports(self.project.ports)
        self.port_list.setCurrentRow(len(self.project.ports) - 1)
        ref = f" to {port.reference_net}" if port.reference_net else ""
        self.statusBar().showMessage(f"Added {port.name} on {port.net or 'no net'}{ref}.")

    def _delete_port(self) -> None:
        row = self.port_list.currentRow()
        if row < 0 or row >= len(self.project.ports):
            return
        name = self.project.ports[row].name
        del self.project.ports[row]
        self._rebuild_ports()
        self.view.set_ports(self.project.ports)
        self.statusBar().showMessage(f"Removed {name}.")

    def _on_port_selected(self, row: int) -> None:
        if row < 0 or row >= len(self.project.ports):
            if self.view.selected() is not None and self.view.selected()[0] == "port":
                self.view.set_selected(None)
            return
        self.view.set_selected(("port", row))
        self.port_r.blockSignals(True)
        self.port_r.setValue(self.project.ports[row].r_ohm)
        self.port_r.blockSignals(False)

    def _on_port_r(self, value: float) -> None:
        row = self.port_list.currentRow()
        if row < 0 or row >= len(self.project.ports):
            return
        self.project.ports[row].r_ohm = float(value)
        self._rebuild_ports()
