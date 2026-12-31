"""Differential pairs. Adding one does not rerun the solver."""

from __future__ import annotations

from pcb_simulator.project import DiffPair


class PairsMixin:
    """Differential pairs. Adding one does not rerun the solver."""

    def _refresh_pair_widgets(self) -> None:
        names = [port.name for port in self.project.ports]
        self.project.pairs = [
            pair for pair in self.project.pairs if pair.positive in names and pair.negative in names
        ]
        for combo in (self.pair_pos, self.pair_neg):
            current = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            if current in names:
                combo.setCurrentText(current)
            combo.blockSignals(False)
        if self.pair_neg.count() > 1 and self.pair_neg.currentText() == self.pair_pos.currentText():
            positive = self.pair_pos.currentText()
            for index in range(self.pair_neg.count()):
                if self.pair_neg.itemText(index) != positive:
                    self.pair_neg.setCurrentIndex(index)
                    break
        row = self.pair_list.currentRow()
        self.pair_list.clear()
        for pair in self.project.pairs:
            self.pair_list.addItem(f"{pair.name}   {pair.positive} − {pair.negative}")
        if 0 <= row < self.pair_list.count():
            self.pair_list.setCurrentRow(row)
        self.results.set_pairs(self.project.pairs)
        self._refresh_save_status()

    def add_differential_pair(self, positive: str, negative: str) -> str | None:
        """Record a pair of existing ports. Returns an error message, or None when it was added."""
        if not positive or not negative:
            return "Choose both legs of the pair."
        if positive == negative:
            return "A differential pair needs two different ports."
        names = {port.name for port in self.project.ports}
        if positive not in names or negative not in names:
            return "Both legs have to be ports on this board."
        for pair in self.project.pairs:
            if {pair.positive, pair.negative} == {positive, negative}:
                return f"{pair.name} already uses {positive} and {negative}."
        used = {pair.name for pair in self.project.pairs}
        number = 1
        while f"D{number}" in used:
            number += 1
        self.project.pairs.append(DiffPair(f"D{number}", positive, negative))
        self._refresh_pair_widgets()
        return None

    def _on_add_pair(self) -> None:
        message = self.add_differential_pair(self.pair_pos.currentText(), self.pair_neg.currentText())
        if message:
            self.statusBar().showMessage(message)
            return
        pair = self.project.pairs[-1]
        self.statusBar().showMessage(
            f"Added {pair.name}. Differential impedance uses the S matrix from the ports; it does not start a new solve."
        )

    def _delete_pair(self) -> None:
        row = self.pair_list.currentRow()
        if row < 0 or row >= len(self.project.pairs):
            return
        name = self.project.pairs[row].name
        del self.project.pairs[row]
        self._refresh_pair_widgets()
        self.statusBar().showMessage(f"Removed {name}.")
