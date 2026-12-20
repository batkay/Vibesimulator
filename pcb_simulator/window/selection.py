"""Clicking a placed component on the canvas, and Delete."""

from __future__ import annotations

class SelectionMixin:
    """Clicking a placed component on the canvas, and Delete."""

    def _on_component_picked(self, hit) -> None:
        if hit is None:
            self.port_list.blockSignals(True)
            self.port_list.setCurrentRow(-1)
            self.port_list.blockSignals(False)
            self.view.set_selected(None)
            return
        if hit[0] == "measure":
            index = int(hit[1])
            marks = self.view.measurements()
            if index < 0 or index >= len(marks):
                return
            self.port_list.blockSignals(True)
            self.port_list.setCurrentRow(-1)
            self.port_list.blockSignals(False)
            self.view.set_selected(("measure", index))
            self.statusBar().showMessage(f"{marks[index][1]}. Delete removes it.")
            return
        index = int(hit[1])
        if index < 0 or index >= len(self.project.ports):
            return
        self.port_list.setCurrentRow(index)
        port = self.project.ports[index]
        self.statusBar().showMessage(f"{port.name} selected. Delete removes it.")

    def _delete_selected(self) -> None:
        if self._gesture_open():
            return
        selected = self.view.selected()
        if selected is not None and selected[0] == "measure":
            index = int(selected[1])
            if 0 <= index < len(self.view.measurements()):
                self.view.remove_measurement(index)
                self.statusBar().showMessage("Removed the measurement.")
            return
        if selected is not None and selected[0] == "port":
            row = int(selected[1])
            if 0 <= row < len(self.project.ports):
                self.port_list.setCurrentRow(row)
            self._delete_port()
            return
        self._delete_port()
