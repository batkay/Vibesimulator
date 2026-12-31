"""Open a board, an ODB++ folder, or a project, and show its saved results."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from pcb_simulator.board import assign_stackup_z, default_reference_net
from pcb_simulator.board.defaults import DEFAULT_EPS_R
from pcb_simulator.calc.load import load_results
from pcb_simulator.calc.tdr import default_eps_eff
from ..board_filter import BOARD_FILTER
from pcb_simulator.importers import load_board
from pcb_simulator.model.trace_path import clear_trace_cache
from pcb_simulator.pdn.io import load_result, pdn_dir
from pcb_simulator.project import apply_stackup, board_path_for, load_project, Project, stackup_payload
from .project_paths import project_file_for


class ProjectOpenMixin:
    """Open a board, an ODB++ folder, or a project, and show its saved results."""

    def _open_board_dialog(self) -> None:
        if self.board is not None:
            self._update_board_dialog(folder=False)
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open board", "", BOARD_FILTER)
        if path:
            self.open_board(path)

    def _open_odb_folder_dialog(self) -> None:
        if self.board is not None:
            self._update_board_dialog(folder=True)
            return
        path = QFileDialog.getExistingDirectory(self, "Open ODB++ folder", "")
        if path:
            self.open_board(path)

    def _open_project_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", "PCB simulator project (*.pcbsim.json)")
        if path:
            self.open_project(path)

    def _new_project_dialog(self) -> None:
        if self._prep_busy():
            self.statusBar().showMessage("Wait for the mesh build to finish before opening another board.")
            return
        folder = QFileDialog.getExistingDirectory(self, "New project", "")
        if not folder:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import board", "", BOARD_FILTER)
        if path:
            self.new_project_at(Path(folder), Path(path))

    def _update_board_dialog(self, folder: bool) -> None:
        """Pick a board again and replace the copy in this project. Cancel leaves the copy as it is."""
        if self._prep_busy():
            self.statusBar().showMessage("Wait for the mesh build to finish before opening another board.")
            return
        start = self.project.source or (str(self.board_path) if self.board_path else "")
        directory = str(Path(start).parent) if start else ""
        if folder:
            path = QFileDialog.getExistingDirectory(self, "Update ODB++ folder", directory)
        else:
            path, _ = QFileDialog.getOpenFileName(self, "Update board", directory, BOARD_FILTER)
        if not path:
            return
        answer = QMessageBox.question(
            self,
            "Update board",
            "Replace the board in this project with the selected file? "
            "Ports and settings stay. Results already solved stay on disk and were solved on the previous import.",
            QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Ok:
            return
        self._replace_imported_board(Path(path))

    def open_board(self, path: str | Path) -> None:
        if self._prep_busy():
            self.statusBar().showMessage("Wait for the mesh build to finish before opening another board.")
            return
        path = Path(path)
        try:
            board = load_board(path)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Could not open board", str(exc))
            return
        self._save_quiet = True
        try:
            self._load_opened_board(path, board)
        finally:
            self._save_quiet = False
        self._remember_saved_project()
        self._refresh_save_status()

    def _load_opened_board(self, path: Path, board) -> None:
        project_path = project_file_for(path)
        if project_path.is_file():
            project = load_project(project_path)
            apply_stackup(board.stackup, project.stackup)
            assign_stackup_z(board.stackup)
            self.project_path = project_path
        else:
            project = Project(
                board=path.name,
                source=str(path.resolve()),
                reference_net=default_reference_net(board.net_names()),
                mode="crop",
                eps_eff=default_eps_eff(board.top_eps()),
            )
            project.stackup = stackup_payload(board.stackup)
            self.project_path = None
        clear_trace_cache()
        self._probe_spec = None
        self.view.clear_measurements()
        self.view.set_probe([])
        self.board = board
        self.board_path = path
        self.project = project
        self.mesh = None
        self.results.clear()
        self.view.set_overlay(None)
        self._pdn_result = None
        self._two_click = ("armed",) if self.view._tool == "port" else None
        self._part_anchor = None
        self._terminal_anchor = None
        self.view.set_two_click(self.view._tool == "port")
        self.setWindowTitle(f"PCB Simulator — {path.name}")
        self._fill_from_project()
        self.view.set_board(board)
        self.view.set_ports(project.ports)
        self._refresh_region()
        self._log_board_notes()
        self._show_saved_results()
        self._show_saved_pdn()

    def open_project(self, path: str | Path) -> None:
        if self._prep_busy():
            self.statusBar().showMessage("Wait for the mesh build to finish before opening another board.")
            return
        path = Path(path)
        try:
            project = load_project(path)
            board_path = board_path_for(path, project)
            if not board_path.exists():
                raise FileNotFoundError(f"Board file not found: {board_path}")
            board = load_board(board_path)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Could not open project", str(exc))
            return
        self._save_quiet = True
        try:
            self._load_opened_project(board_path, board, project, path)
        finally:
            self._save_quiet = False
        self._remember_saved_project()
        self._refresh_save_status()

    def _load_opened_project(self, board_path: Path, board, project: Project, project_path: Path) -> None:
        apply_stackup(board.stackup, project.stackup)
        assign_stackup_z(board.stackup)
        clear_trace_cache()
        self.project_path = project_path
        self._probe_spec = None
        self.view.clear_measurements()
        self.view.set_probe([])
        self.board = board
        self.board_path = board_path
        self.project = project
        self.mesh = None
        self.results.clear()
        self.view.set_overlay(None)
        self._pdn_result = None
        self._part_anchor = None
        self._terminal_anchor = None
        self.setWindowTitle(f"PCB Simulator — {board_path.name}")
        self._fill_from_project()
        self.view.set_board(board)
        self.view.set_ports(project.ports)
        self._refresh_region()
        self._log_board_notes()
        self._show_saved_results()
        self._show_saved_pdn()

    def _show_saved_results(self) -> None:
        """Show the last finished run, so a relaunch does not throw away the plot."""
        home = self._sim_home()
        if home is None:
            return
        path = home / ".sim" / "current" / "results.npz"
        if not path.is_file():
            return
        try:
            results = load_results(path)
        except (OSError, ValueError, KeyError):
            return
        self._job_dir = path.parent
        eps = self.project.eps_eff or default_eps_eff(self.board.top_eps() if self.board else DEFAULT_EPS_R)
        self.results.show_results(results, eps)
        self._announce_decay()
        self.statusBar().showMessage("Showing the last saved results.")

    def _show_saved_pdn(self) -> None:
        """Reload a finished PDN next to the S-parameter results. A launch with no board stays empty."""
        home = self._sim_home()
        if home is None:
            return
        result = load_result(pdn_dir(home))
        if result is None:
            return
        self._pdn_result = result
        self.results.show_pdn(result, switch=False)
