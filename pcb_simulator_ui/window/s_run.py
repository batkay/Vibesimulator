"""S parameters: build the job in the solver Python (prepare_worker) before openEMS starts."""

from __future__ import annotations

import json
import shutil

from pathlib import Path

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QApplication, QMessageBox

from pcb_simulator.sim.job.codec import mesh_from_dict, request_to_dict
from pcb_simulator.sim.progress import describe_prep, prep_failure_message
from .solver_process import _child_env, _guess_python, _settings


class SParamRunMixin:
    """S parameters: build the job in the solver Python (prepare_worker) before openEMS starts."""

    def run_simulation(self) -> None:
        if self.board is None or self.board_path is None:
            return
        if self._process is not None or self._prep_busy():
            self.statusBar().showMessage("A simulation is already running.")
            return
        if not self._ensure_project_folder():
            return
        job_dir = self.project_path.parent / ".sim" / "next"
        self._log_line("Building the mesh…", "app")
        self._begin_prep(
            {
                "board": self.board,
                "crop": self._crop(),
                "ports": list(self.project.ports),
                "mesh_settings": self._mesh_settings(),
                "n_freq": self.project.n_freq,
                "end_criteria": self.project.end_criteria,
                "nr_ts": self.project.nr_ts,
                "threads": self.project.threads,
                "stop": self.project.stop,
                "conductivity": self.project.conductivity,
                "job_dir": str(job_dir),
            },
            job_dir,
            "si",
        )

    def _begin_prep(self, request: dict, job_dir: Path, kind: str) -> None:
        solver = str(_settings().value("solver_python", "") or "").strip() or _guess_python()
        self._job_kind = kind
        self._solver = solver
        self._job_dir = job_dir
        self.run_btn.setEnabled(False)
        if kind == "pdn":
            self.pdn_btn.setEnabled(False)
        self._set_cancel_enabled(True)
        self.preflight.setText("Building the mesh…")
        self.statusBar().showMessage("Building the mesh. Pan and scroll stay available. The run uses the board as it was when you clicked Run.")
        self._prep_text = ""
        self._prep_buf = ""
        QApplication.processEvents()
        request_path = job_dir.parent / "prep_request.json"
        request_path.parent.mkdir(parents=True, exist_ok=True)
        request_path.write_text(json.dumps(request_to_dict(request)), encoding="utf-8")
        self._prep_request = request_path
        prep = QProcess(self)
        prep.setProcessEnvironment(_child_env())
        prep.setWorkingDirectory(str(job_dir.parent))
        prep.setProgram(solver)
        prep.setArguments(["-m", "pcb_simulator.sim.prepare_worker", str(request_path)])
        prep.readyReadStandardOutput.connect(self._read_prep_out)
        prep.readyReadStandardError.connect(self._read_prep_err)
        prep.finished.connect(self._on_prepared)
        prep.errorOccurred.connect(self._on_prep_error)
        self._prep = prep
        prep.start()

    def _read_prep_out(self) -> None:
        prep = self._prep
        if prep is None:
            return
        self._take_prep(bytes(prep.readAllStandardOutput()).decode("utf-8", "replace"))

    def _read_prep_err(self) -> None:
        prep = self._prep
        if prep is None:
            return
        self._take_prep(bytes(prep.readAllStandardError()).decode("utf-8", "replace"))

    def _take_prep(self, chunk: str) -> None:
        if not chunk:
            return
        self._prep_buf += chunk.replace("\r\n", "\n").replace("\r", "\n")
        while "\n" in self._prep_buf:
            line, self._prep_buf = self._prep_buf.split("\n", 1)
            self._prep_text += line + "\n"
            self._show_prep_line(line.rstrip())

    def _show_prep_line(self, line: str) -> None:
        if not line.startswith("PCB_PREP "):
            if line:
                self._log_line(line)
            return
        try:
            payload = json.loads(line[len("PCB_PREP ") :])
        except json.JSONDecodeError:
            self._log_line(line)
            return
        text = describe_prep(payload)
        if not text or payload.get("event") == "error":
            return
        self._log_line(text)
        self.preflight.setText(text)
        self.statusBar().showMessage(text)

    def _on_prep_error(self, error) -> None:
        if error != QProcess.ProcessError.FailedToStart:
            return
        self._prep = None
        self._unlock_after_prep()
        self._log_line("The solver interpreter did not start. Set it on the Settings tab.", "error")
        self.statusBar().showMessage("The solver interpreter did not start.")

    def _unlock_after_prep(self) -> None:
        self.view.setEnabled(True)
        self.run_btn.setEnabled(True)
        self.pdn_btn.setEnabled(True)
        self._set_cancel_enabled(False)

    def _on_prepared(self, exit_code: int, _status) -> None:
        prep = self._prep
        if prep is not None:
            self._take_prep(bytes(prep.readAllStandardOutput()).decode("utf-8", "replace"))
            self._take_prep(bytes(prep.readAllStandardError()).decode("utf-8", "replace"))
        if self._prep_buf.strip():
            leftover = self._prep_buf
            self._prep_buf = ""
            self._prep_text += leftover
            self._show_prep_line(leftover.rstrip("\n"))
        self._prep = None
        self.view.setEnabled(True)
        cancelled = self._prep_cancelled
        self._prep_cancelled = False
        if cancelled:
            self._unlock_after_prep()
            self.statusBar().showMessage("Mesh build cancelled.")
            if self._prep_request is not None:
                self._prep_request.unlink(missing_ok=True)
                self._prep_request = None
            return
        text = self._prep_text
        if self._prep_request is not None:
            self._prep_request.unlink(missing_ok=True)
            self._prep_request = None
        prep_path = self._job_dir / "prep_mesh.json" if self._job_dir is not None else None
        if exit_code != 0 or prep_path is None or not prep_path.is_file():
            self._unlock_after_prep()
            message = prep_failure_message(text, exit_code)
            self.preflight.setText(message)
            self._log_line(message, "error")
            self.statusBar().showMessage(message)
            return
        loaded = json.loads(prep_path.read_text(encoding="utf-8"))
        mesh = mesh_from_dict(loaded["mesh"])
        warnings = list(loaded["warnings"])
        self._show_preflight(mesh, warnings)
        _warn, confirm = self._cell_limits()
        if mesh.cell_count > confirm:
            answer = QMessageBox.question(
                self,
                "Large mesh",
                f"This mesh has {mesh.cell_count:,} cells. Rough field memory is {mesh.ram_bytes_rough() / 1e6:.0f} MB. "
                "openEMS allocates the full operator before compressing it, so the peak is higher than that figure. Run it anyway?",
            )
            if answer != QMessageBox.Yes:
                self._unlock_after_prep()
                if self._job_dir is not None and self._job_dir.exists():
                    shutil.rmtree(self._job_dir, ignore_errors=True)
                return
        self.mesh = mesh
        self.view.set_mesh(mesh)
        self.run_btn.setEnabled(False)
        self._start_process(self._solver, self._job_dir)

    def _prep_busy(self) -> bool:
        prep = self._prep
        return prep is not None and prep.state() != QProcess.ProcessState.NotRunning
