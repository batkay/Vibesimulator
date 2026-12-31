"""Touchstone, CSV, and PDN CSV export."""

from __future__ import annotations

from PySide6.QtWidgets import QFileDialog

from pcb_simulator.calc.csv_export import write_csv
from pcb_simulator.calc.differential import differential_export
from pcb_simulator.calc.touchstone import write_touchstone
from pcb_simulator.pdn.io import write_csv as write_pdn_csv


class ExportMixin:
    """Touchstone, CSV, and PDN CSV export."""

    def export_touchstone(self) -> None:
        ntwk = self.results.simulated_network()
        if ntwk is None:
            self.statusBar().showMessage("There are no results to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Touchstone", "board.s2p", "Touchstone (*.s1p *.s2p *.s3p *.s4p *.snp)")
        if not path:
            return
        write_touchstone(ntwk, path)
        self.statusBar().showMessage(f"Wrote {path}. The file keeps the simulated port impedance.")

    def export_csv(self) -> None:
        ntwk = self.results.simulated_network()
        if ntwk is None:
            self.statusBar().showMessage("There are no results to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "results.csv", "CSV (*.csv)")
        if not path:
            return
        names = list(self.results._names)
        pairs = differential_export(ntwk, self.project.pairs, names)
        tdr_ntwk = self.results.simulated_tdr_network()
        if tdr_ntwk is not ntwk:
            undamped = differential_export(tdr_ntwk, self.project.pairs, names)
            for pair, raw in zip(pairs, undamped):
                pair.update({key: raw[key] for key in ("t_diff", "z_diff", "z_common")})
        write_csv(path, ntwk, names, pairs, self.results._excitations, tdr_ntwk=tdr_ntwk)
        self.statusBar().showMessage(f"Wrote {path}. The file keeps the simulated port impedance.")

    def export_pdn_csv(self) -> None:
        if self._pdn_result is None:
            self.statusBar().showMessage("There is no PDN result to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export PDN CSV", "pdn.csv", "CSV (*.csv)")
        if not path:
            return
        write_pdn_csv(path, self._pdn_result)
        self.statusBar().showMessage(f"Wrote {path}.")
