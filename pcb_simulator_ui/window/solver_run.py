"""The openEMS worker process: its output lines, finish, and Cancel."""

from __future__ import annotations

import json

from pathlib import Path

from PySide6.QtCore import QProcess

from pcb_simulator.board.defaults import DEFAULT_EPS_R
from pcb_simulator.calc.load import load_results
from pcb_simulator.calc.tdr import default_eps_eff
from pcb_simulator.sim.progress import describe_sim
from .project_paths import promote_run
from .solver_dialog import SOLVER_HELP
from .solver_process import _child_env, solver_exit_message


class SolverRunMixin:
    """The openEMS worker process: its output lines, finish, and Cancel."""

    def _start_process(self, solver: str, job_dir: Path) -> None:
        proc = QProcess(self)
        proc.setProcessEnvironment(_child_env())
        proc.setWorkingDirectory(str(job_dir))
        proc.setProgram(solver)
        proc.setArguments(["-m", "pcb_simulator.sim.worker", str(job_dir)])
        proc.readyReadStandardOutput.connect(self._read_output)
        proc.readyReadStandardError.connect(self._read_error)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_process_error)
        self._process = proc
        self._stdout_buf = ""
        self.run_btn.setEnabled(False)
        self._set_cancel_enabled(True)
        self._log_line(f"Starting {solver} -m pcb_simulator.sim.worker", "app")
        proc.start()

    def _on_process_error(self, error) -> None:
        if error != QProcess.ProcessError.FailedToStart:
            return
        self._process = None
        self.run_btn.setEnabled(True)
        self.pdn_btn.setEnabled(True)
        self._set_cancel_enabled(False)
        self._log_line("The solver interpreter did not start. Set it on the Settings tab.", "error")
        self.statusBar().showMessage("The solver interpreter did not start.")

    def _read_output(self) -> None:
        if self._process is None:
            return
        chunk = bytes(self._process.readAllStandardOutput()).decode("utf-8", "replace")
        # openEMS rewrites a progress line with carriage returns. Treat each
        # rewrite as its own line so the buffer cannot grow without bound.
        self._stdout_buf += chunk.replace("\r\n", "\n").replace("\r", "\n")
        if len(self._stdout_buf) > 1_000_000:
            self._stdout_buf = self._stdout_buf[-200_000:]
        while "\n" in self._stdout_buf:
            line, self._stdout_buf = self._stdout_buf.split("\n", 1)
            self._handle_line(line.rstrip())

    def _read_error(self) -> None:
        if self._process is None:
            return
        text = bytes(self._process.readAllStandardError()).decode("utf-8", "replace").rstrip()
        if text:
            self._log_line(text)

    def _handle_line(self, line: str) -> None:
        if not line:
            return
        if not line.startswith("PCB_SIM "):
            self._log_line(line)
            return
        try:
            payload = json.loads(line[len("PCB_SIM ") :])
        except json.JSONDecodeError:
            self._log_line(line)
            return
        event = payload.get("event")
        sentence = describe_sim(payload)
        if sentence:
            self._log_line(sentence)
            self.preflight.setText(sentence)
            self.statusBar().showMessage(sentence)
            return
        if event == "start":
            cells = payload.get("cells", [])
            self.statusBar().showMessage(f"Solving {cells} cells, {payload.get('ports')} ports")
        elif event == "excite":
            self.statusBar().showMessage(
                f"Excitation {int(payload.get('index', 0)) + 1}/{payload.get('count')} ({payload.get('port')})"
            )
        elif event == "error":
            self._log_line(payload.get("message", "solver error"), "error")
        elif event == "done":
            self.statusBar().showMessage("Solver finished.")
        self._log_line(line)

    def _on_finished(self, exit_code: int, _status) -> None:
        self._read_output()
        self._process = None
        self.run_btn.setEnabled(True)
        self.pdn_btn.setEnabled(True)
        self._set_cancel_enabled(False)
        if exit_code == 2:
            self._log_line(SOLVER_HELP, "error")
            self.statusBar().showMessage("openEMS is not importable in the solver Python.")
            return
        if exit_code != 0 or self._job_dir is None:
            message = solver_exit_message(exit_code)
            self._log_line(message, "error")
            self.statusBar().showMessage(message)
            return
        result_path = self._job_dir / "results.npz"
        if not result_path.is_file():
            self.statusBar().showMessage("The solver finished without results.npz.")
            return
        if self._job_kind == "pdn":
            self._load_pdn_field(load_results(result_path), result_path.parent)
            return
        try:
            self._job_dir = promote_run(self._job_dir)
        except OSError as exc:
            self._log_line(f"The new results stay in {self._job_dir}. Replacing .sim/current failed: {exc}", "error")
        result_path = self._job_dir / "results.npz"
        results = load_results(result_path)
        eps = self.project.eps_eff or (
            default_eps_eff(self.board.top_eps()) if self.board else default_eps_eff(DEFAULT_EPS_R)
        )
        self.results.show_results(results, eps)
        self._announce_decay()
        self.statusBar().showMessage("Results loaded.")

    def _announce_decay(self) -> None:
        """The undecayed-run notice goes in the solver log. The results tab does not keep it."""
        notice = self.results.decay_notice
        if notice:
            self._log_line(notice, "error")

    def _set_cancel_enabled(self, enabled: bool) -> None:
        self.cancel_btn.setEnabled(enabled)
        for button in self._extra_cancels:
            button.setEnabled(enabled)

    def cancel_simulation(self) -> None:
        if self._prep is not None and self._prep.state() != QProcess.ProcessState.NotRunning:
            self._prep_cancelled = True
            self._prep.kill()
            self.statusBar().showMessage("Mesh build cancelled.")
            return
        if self._process is not None:
            self._process.kill()
            self.statusBar().showMessage("Cancel requested.")
