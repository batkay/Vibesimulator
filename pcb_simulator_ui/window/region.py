"""Layers, nets, reference, crop rectangle, margin, Port nets, and Auto crop."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHeaderView,
    QListWidget,
    QListWidgetItem,
    QRadioButton,
    QTableWidget,
    QVBoxLayout,
)

from pcb_simulator.board import default_reference_net
from pcb_simulator.model.crop import auto_crop_nets, bounds_of_nets, region_polygon, region_ring
from pcb_simulator.project import suggest_power_net
from ..view.widgets import clip_list, flex_combo, flex_width


class RegionMixin:
    """Layers, nets, reference, crop rectangle, margin, Port nets, and Auto crop."""

    def _build_region_controls(self) -> None:
        self.layer_box = QVBoxLayout()
        self.net_list = QListWidget()
        self.net_list.itemChanged.connect(self._on_nets_changed)
        self.net_list.itemClicked.connect(self._on_net_clicked)
        clip_list(self.net_list)
        self.reference = QComboBox()
        self.reference.currentTextChanged.connect(self._on_reference)
        flex_combo(self.reference)
        self.stack_table = QTableWidget(0, 5)
        self.stack_table.setHorizontalHeaderLabels(["Layer", "Kind", "mm", "εr", "tanδ"])
        header = self.stack_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setMinimumSectionSize(24)
        header_tips = (
            "Layer name",
            "Copper or dielectric",
            "Thickness in millimetres. Copper thickness is stored and is not meshed.",
            "Relative permittivity",
            "Loss tangent at 10 GHz. The job stores Debye poles from 1 MHz to 200 GHz. The field solve uses them when this openEMS has the Debye updater. Otherwise the layer stays lossless. Blank or 0 is lossless either way.",
        )
        for index, tip in enumerate(header_tips):
            item = self.stack_table.horizontalHeaderItem(index)
            if item is not None:
                item.setToolTip(tip)
        self.stack_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.stack_table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.stack_table.setMinimumHeight(120)
        flex_width(self.stack_table)
        self.stack_table.itemChanged.connect(self._on_stackup_edited)
        self.mode_crop = QRadioButton("Crop")
        self.mode_outline = QRadioButton("Whole outline")
        self.mode_crop.setChecked(True)
        self.mode_crop.toggled.connect(self._on_mode)
        self.margin = QDoubleSpinBox()
        self.margin.setRange(0.0, 50.0)
        self.margin.setDecimals(2)
        self.margin.setValue(2.0)
        self.margin.setSuffix(" mm")
        self.margin.setToolTip(
            "Extra board kept around the crop, clipped to the outline. "
            "It holds the ground plane and dielectric next to the trace. "
            "The absorbing boundary is farther out than this; the mesher adds that air on its own."
        )
        self.margin.valueChanged.connect(self._on_margin)

    def _rebuild_layers(self) -> None:
        while self.layer_box.count():
            item = self.layer_box.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if self.board is None:
            shelf = getattr(self, "_shelf", None)
            if shelf is not None:
                shelf._place_panel()
            return
        for name in self.board.copper_names_top_to_bottom():
            box = QCheckBox(name)
            box.setChecked(True)
            flex_width(box)
            box.toggled.connect(self._on_layers)
            self.layer_box.addWidget(box)
        edge = QCheckBox("Edge.Cuts")
        edge.setChecked(True)
        flex_width(edge)
        edge.toggled.connect(self._on_layers)
        self.layer_box.addWidget(edge)
        self.layer_box.addStretch(1)
        shelf = getattr(self, "_shelf", None)
        if shelf is not None:
            shelf._place_panel()

    def _rebuild_nets(self) -> None:
        self.net_list.blockSignals(True)
        self.net_list.clear()
        names = self.board.net_names() if self.board else []
        selected = set(self.project.selected_nets)
        for name in names:
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if name in selected else Qt.Unchecked)
            self.net_list.addItem(item)
        if names and self.project.reference_net not in names:
            self.project.reference_net = default_reference_net(names)
        self.reference.blockSignals(True)
        self.reference.clear()
        self.reference.addItems(names)
        if self.project.reference_net in names:
            self.reference.setCurrentText(self.project.reference_net)
        self.reference.blockSignals(False)
        self.power_net.blockSignals(True)
        self.power_net.clear()
        self.power_net.addItem("")
        self.power_net.addItems(names)
        chosen = self.project.power_net if self.project.power_net in names else suggest_power_net(names)
        if chosen:
            self.power_net.setCurrentText(chosen)
            self.project.power_net = chosen
        self.power_net.blockSignals(False)
        self.net_list.blockSignals(False)

    def _checked_nets(self) -> list[str]:
        names = []
        for row in range(self.net_list.count()):
            item = self.net_list.item(row)
            if item.checkState() == Qt.Checked:
                names.append(item.text())
        return names

    def _on_layers(self) -> None:
        names = set()
        for index in range(self.layer_box.count()):
            widget = self.layer_box.itemAt(index).widget()
            if isinstance(widget, QCheckBox) and widget.isChecked() and widget.text() != "Edge.Cuts":
                names.add(widget.text())
        edge_on = True
        for index in range(self.layer_box.count()):
            widget = self.layer_box.itemAt(index).widget()
            if isinstance(widget, QCheckBox) and widget.text() == "Edge.Cuts":
                edge_on = widget.isChecked()
        self.view.show_outline = edge_on
        self.view.set_visible_layers(names)

    def _on_nets_changed(self, _item) -> None:
        if self._filling:
            return
        self.project.selected_nets = self._checked_nets()
        self._refresh_region()

    def _on_net_clicked(self, item: QListWidgetItem) -> None:
        self._highlight_net(item.text())

    def _highlight_net(self, net: str) -> None:
        self.view.set_highlight("" if self.view.highlight_net == net else net)

    def _on_reference(self, name: str) -> None:
        if self._filling or not name:
            return
        self.project.reference_net = name
        self._refresh_save_status()

    def _on_mode(self, _checked: bool) -> None:
        if self._filling:
            return
        self.project.mode = "outline" if self.mode_outline.isChecked() else "crop"
        self._refresh_region()

    def _on_margin(self, value: float) -> None:
        if self._filling:
            return
        self.project.margin_mm = float(value)
        self._refresh_region()

    def _on_signal_only(self, _checked: bool) -> None:
        if self._filling:
            return
        if self.board is None:
            self._pull_widgets()
            self._refresh_save_status()
            return
        self._refresh_region()

    def _on_crop_rect(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.project.rect = (float(x0), float(y0), float(x1), float(y1))
        self.project.mode = "crop"
        self._filling = True
        self.mode_crop.setChecked(True)
        self._filling = False
        self._refresh_region()
        self.statusBar().showMessage(
            f"Crop {min(x0, x1):.2f},{min(y0, y1):.2f} to {max(x0, x1):.2f},{max(y0, y1):.2f} mm, plus {self.margin.value():.2f} mm"
        )

    def _clear_rect(self) -> None:
        self.project.rect = None
        self._refresh_region()

    def _auto_crop(self) -> None:
        if self.board is None:
            self.statusBar().showMessage("Open a board before cropping.")
            return
        self._pull_widgets()
        names = auto_crop_nets(
            [port.net for port in self.project.ports],
            self.project.selected_nets,
            self._reference_names(),
        )
        if not names:
            self.statusBar().showMessage(
                "Auto crop needs a port on a signal net, or a checked net other than the reference."
            )
            return
        extra: list[tuple[float, float]] = []
        chosen = set(names)
        for port in self.project.ports:
            if port.net not in chosen:
                continue
            extra.append((port.start[0], port.start[1]))
            extra.append((port.stop[0], port.stop[1]))
            if port.marks is not None:
                extra.extend(port.marks)
        bounds = bounds_of_nets(self.board, chosen, extra)
        if bounds is None:
            self.statusBar().showMessage(f"No copper found for {', '.join(names)}.")
            return
        x0, y0, x1, y1 = bounds
        self.project.rect = bounds
        self.project.mode = "crop"
        self._filling = True
        self.mode_crop.setChecked(True)
        self._filling = False
        self._refresh_region()
        self.statusBar().showMessage(
            f"Crop around {', '.join(names)}: {min(x0, x1):.2f},{min(y0, y1):.2f} to "
            f"{max(x0, x1):.2f},{max(y0, y1):.2f} mm, plus {self.margin.value():.2f} mm. "
            "The reference plane stays inside that box."
        )

    def _refresh_region(self) -> None:
        if self.board is None:
            return
        self._pull_widgets()
        region = region_polygon(self.board, self.project.crop_settings())
        ring = region_ring(region) if not region.is_empty else None
        self.view.set_region(ring)
        self.view.set_ports(self.project.ports)
        self._refresh_save_status()
