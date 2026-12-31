"""Copy the project into the widgets, and the widgets back into the project."""

from __future__ import annotations

from pcb_simulator.calc.tdr import default_eps_eff


class ProjectSyncMixin:
    """Copy the project into the widgets, and the widgets back into the project."""

    def _fill_from_project(self) -> None:
        self._filling = True
        project = self.project
        board = self.board
        self.mode_crop.setChecked(project.mode != "outline")
        self.mode_outline.setChecked(project.mode == "outline")
        self.margin.setValue(project.margin_mm)
        self._fill_run_settings(project)
        self._rebuild_layers()
        self._rebuild_nets()
        self._rebuild_stack()
        self._rebuild_ports()
        if project.eps_eff:
            self.results.eps.setValue(float(project.eps_eff))
        elif board is not None:
            self.results.eps.setValue(default_eps_eff(board.top_eps()))
        if project.vrm is not None:
            self.vrm_v.setValue(project.vrm.volts)
            self.vrm_r.setValue(project.vrm.r_ohm)
            self.vrm_l.setValue(project.vrm.l_nh)
        self._rebuild_ac_layers()
        self._filling = False
        self._refresh_pdn_lists()

    def _pull_widgets(self) -> None:
        self.project.mode = "outline" if self.mode_outline.isChecked() else "crop"
        self.project.margin_mm = float(self.margin.value())
        self._pull_run_settings(self.project)
        self.project.selected_nets = self._checked_nets()
        self.project.eps_eff = float(self.results.eps.value())
