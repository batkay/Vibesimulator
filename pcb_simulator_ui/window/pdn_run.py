"""The PDN run: DC sheet solve on a thread, then the optional openEMS field run."""

from __future__ import annotations

from pathlib import Path

from pcb_simulator.pdn.circuit import PdnPart, PdnTerminal
from pcb_simulator.pdn.em import field_impedance
from pcb_simulator.pdn.io import pdn_dir, pdn_em_dir, save_result
from pcb_simulator.sim.job import load_job, pdn_mesh_settings
from .pdn_thread import _PdnThread


class PdnRunMixin:
    """The PDN run: DC sheet solve on a thread, then the optional openEMS field run."""

    def _on_overlay(self, mode: str) -> None:
        result = self._pdn_result
        if not mode or result is None:
            self.view.set_overlay(None)
            return
        cells = result.voltages if mode == "voltage" else result.density
        self.view.set_overlay(cells or None)

    def run_pdn(self) -> None:
        """DC IR drop and the AC sweep on one grid. Leaves ``.sim/current`` alone."""
        if self.board is None or self.board_path is None:
            self.statusBar().showMessage("Open a board before running the PDN.")
            return
        if self._pdn_thread is not None and self._pdn_thread.isRunning():
            self.statusBar().showMessage("A PDN solve is already running.")
            return
        field_busy = self._process is not None or self._prep_busy()
        if field_busy and self._job_kind == "pdn":
            self.statusBar().showMessage("A PDN field run is already going.")
            return
        self._want_field = not field_busy
        if field_busy:
            self._log_line("An S-parameter run is still going. This click solves the DC drop only.", "app")
        self._pull_widgets()
        if self.project.vrm is None:
            self.statusBar().showMessage("Place a VRM on the power net.")
            return
        if not self.project.loads:
            self.statusBar().showMessage("Place at least one load.")
            return
        if not self.project.power_net:
            self.statusBar().showMessage("Choose the power net on the Board tab.")
            return
        if not self.project.reference_net:
            self.statusBar().showMessage("Click the VRM ground to set the reference net.")
            return
        if not self._ensure_project_folder():
            return
        vrm, loads, parts = self._pdn_terminals()
        self.pdn_btn.setEnabled(False)
        self._log_line("Solving the PDN grid…", "app")
        self.statusBar().showMessage("Solving the PDN grid.")
        thread = _PdnThread(
            self.board,
            self._crop(),
            self.project.power_net,
            self.project.reference_net,
            self.project.pitch_mm,
            self.project.conductivity,
            self.project.plating_mm,
            self.project.ac_power_layer,
            self.project.ac_ground_layer,
            vrm,
            loads,
            parts,
            None,
            None,
        )
        thread.finished_ok.connect(self._on_pdn_done)
        self._pdn_thread = thread
        thread.start()

    def _pdn_terminals(self):
        record = self.project.vrm
        vrm = PdnTerminal(
            record.name,
            record.x,
            record.y,
            record.net,
            layer=record.layer,
            volts=record.volts,
            amps=0.0,
            r_ohm=record.r_ohm,
            l_nh=record.l_nh,
            gx=record.gx,
            gy=record.gy,
            g_layer=record.g_layer,
        )
        loads = [
            PdnTerminal(
                item.name,
                item.x,
                item.y,
                item.net,
                layer=item.layer,
                volts=0.0,
                amps=item.amps,
                gx=item.gx,
                gy=item.gy,
                g_layer=item.g_layer,
            )
            for item in self.project.loads
        ]
        parts = [
            PdnPart(
                item.name,
                item.ax,
                item.ay,
                item.net_a,
                item.bx,
                item.by,
                item.net_b,
                r_ohm=item.r_ohm,
                l_nh=item.l_nh,
                c_nf=item.c_nf,
                layer_a=item.layer_a,
                layer_b=item.layer_b,
            )
            for item in self.project.parts
        ]
        return vrm, loads, parts

    def _on_pdn_done(self, result) -> None:
        thread = self._pdn_thread
        self._pdn_thread = None
        if thread is not None:
            thread.wait(1000)
        self.pdn_btn.setEnabled(True)
        self._pdn_result = result
        for note in result.warnings:
            self._log_line(note, "board")
        self._log_line(result.message, "app" if result.ok else "error")
        if result.ok and self.project_path is not None:
            folder = pdn_dir(self.project_path.parent)
            save_result(folder, result)
            self._log_line(f"Wrote {folder}", "app")
        self.results.show_pdn(result, switch=True)
        connected = next((drop for drop in result.drops if drop.get("connected") and drop.get("loop_mv") is not None), None)
        if connected is not None:
            self.statusBar().showMessage(f"{connected['name']} loop drop {connected['loop_mv']:.2f} mV.")
        else:
            self.statusBar().showMessage(result.message)
        start_field = result.ok and self._want_field and self._process is None and not self._prep_busy()
        self._want_field = False
        if start_field:
            self._start_pdn_field()

    def _start_pdn_field(self) -> None:
        if self.board is None or self.board_path is None:
            return
        if self._process is not None or self._prep_busy():
            self._log_line("The field run waits. Another openEMS job is still going.", "app")
            return
        if not self._ensure_project_folder():
            return
        vrm, loads, parts = self._pdn_terminals()
        job_dir = pdn_em_dir(self.project_path.parent)
        self._log_line("Building the PDN field mesh…", "app")
        self._begin_prep(
            {
                "kind": "pdn",
                "board": self.board,
                "crop": self._crop(),
                "power_net": self.project.power_net,
                "reference_net": self.project.reference_net,
                "vrm": vrm,
                "loads": loads,
                "parts": parts,
                "conductivity": self.project.conductivity,
                "mesh_settings": pdn_mesh_settings(self.project.pdn_f_max_hz, self.project.pdn_signal_mesh),
                "n_freq": self.project.pdn_n_freq,
                "end_criteria": self.project.end_criteria,
                "nr_ts": self.project.nr_ts,
                "threads": self.project.threads,
                "job_dir": str(job_dir),
            },
            job_dir,
            "pdn",
        )

    def _load_pdn_field(self, results: dict, directory: Path) -> None:
        result = self._pdn_result
        if result is None:
            self.statusBar().showMessage("The field run finished without a DC result.")
            return
        job = load_job(directory / "job.json")
        result.field_freq_hz = results["freq"]
        result.field_impedance = field_impedance(
            results["freq"],
            results["S"],
            results["z0"],
            list(results["port_names"]),
            list(job.get("load_ports") or []),
            list(job.get("stamps") or []),
        )
        result.field_decayed = bool(results.get("decayed", True))
        if not result.field_decayed:
            note = "The field run hit the timestep cap before the energy limit. The impedance curve is unfinished."
            if note not in result.warnings:
                result.warnings.append(note)
        if self.project_path is not None:
            save_result(pdn_dir(self.project_path.parent), result)
        self.results.show_pdn(result, switch=True)
        if result.field_decayed:
            self.statusBar().showMessage("Field impedance loaded.")
        else:
            self.statusBar().showMessage("Field impedance loaded. The run did not decay.")
