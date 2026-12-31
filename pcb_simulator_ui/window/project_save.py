"""Save, Save as, a new project folder, and Update board."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox

from pcb_simulator.board import assign_stackup_z, default_reference_net
from pcb_simulator.calc.tdr import default_eps_eff
from pcb_simulator.importers import load_board
from pcb_simulator.model.trace_path import clear_trace_cache
from pcb_simulator.project import apply_stackup, board_reference, import_board, Project, project_fingerprint, save_project, stackup_payload
from .project_paths import project_file_for


class ProjectSaveMixin:
    """Save, Save as, a new project folder, and Update board."""

    def save_project(self) -> None:
        if self.board is None or self.board_path is None:
            return
        if self.project_path is None or not self.project_path.is_file():
            self.save_project_as()
            return
        self._write_project(self.project_path)

    def save_project_as(self) -> None:
        """Ask for a folder, copy the working board into it, and switch to that project."""
        if self.board is None or self.board_path is None:
            self.statusBar().showMessage("Open a board before saving a project.")
            return
        folder = QFileDialog.getExistingDirectory(self, "Save project as", "")
        if not folder:
            return
        self.save_into(Path(folder))

    def save_into(self, folder: Path) -> None:
        """Copy the working board into ``folder`` and write ``<folder>/<folder>.pcbsim.json``.

        The previous project file is left as last saved. ``.sim`` is not copied.
        """
        if self.board is None or self.board_path is None:
            return
        folder = Path(folder)
        try:
            folder.mkdir(parents=True, exist_ok=True)
            original = self.project.source or str(Path(self.board_path).resolve())
            dest = import_board(folder, self.board_path)
        except OSError as exc:
            QMessageBox.warning(self, "Save project", str(exc))
            return
        self.board_path = dest
        self.project_path = folder / f"{folder.name}.pcbsim.json"
        self.project.source = str(Path(original).resolve())
        self._write_project(self.project_path)

    def new_project_at(self, folder: Path, source: Path) -> None:
        """Start a project in ``folder`` from a copy of ``source``. Ports and settings start over."""
        if self._prep_busy():
            self.statusBar().showMessage("Wait for the mesh build to finish before opening another board.")
            return
        folder = Path(folder)
        source = Path(source)
        project_path = folder / f"{folder.name}.pcbsim.json"
        if project_path.is_file():
            QMessageBox.warning(
                self,
                "New project",
                f"{project_path.name} is already in that folder. Open that project.",
            )
            return
        try:
            folder.mkdir(parents=True, exist_ok=True)
            dest = import_board(folder, source)
            board = load_board(dest)
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "New project", str(exc))
            return
        project = Project(
            board=board_reference(project_path, dest),
            source=str(source.resolve()),
            reference_net=default_reference_net(board.net_names()),
            mode="crop",
            eps_eff=default_eps_eff(board.top_eps()),
        )
        project.stackup = stackup_payload(board.stackup)
        save_project(project_path, project)
        self._save_quiet = True
        try:
            self._load_opened_project(dest, board, project, project_path)
        finally:
            self._save_quiet = False
        self._remember_saved_project()
        self._refresh_save_status()
        self.statusBar().showMessage(f"Saved {project_path.name}")

    def _replace_imported_board(self, source: Path) -> None:
        """Reload geometry from ``source``. Ports and settings stay. A project folder replaces its copy."""
        if self.board is None or self._prep_busy():
            self.statusBar().showMessage("Wait for the mesh build to finish before opening another board.")
            return
        source = Path(source)
        if not source.exists():
            QMessageBox.warning(self, "Update board", f"Board file not found: {source}")
            return
        had_results = self._results_on_disk()
        try:
            if self._project_owns_copy():
                dest = import_board(self.project_path.parent, source)
                board = load_board(dest)
                board_path = dest
            else:
                board = load_board(source)
                board_path = source.resolve()
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "Update board", str(exc))
            return
        apply_stackup(board.stackup, self.project.stackup)
        assign_stackup_z(board.stackup)
        self._save_quiet = True
        try:
            clear_trace_cache()
            self.board = board
            self.board_path = board_path
            self.project.source = str(source.resolve())
            self.mesh = None
            self._fill_from_project()
            self.view.set_board(board)
            self.view.set_ports(self.project.ports)
            self._refresh_region()
            self._log_board_notes()
        finally:
            self._save_quiet = False
        if had_results:
            self._log_line(
                "The board was replaced. Results already solved stay on disk and were solved on the previous import.",
                "app",
            )
        self._refresh_save_status()
        self.statusBar().showMessage(f"Updated the board from {source.name}")

    def _write_project(self, path: Path) -> None:
        self._pull_widgets()
        self._stamp_board_identity()
        save_project(path, self.project)
        self._saved_fingerprint = project_fingerprint(self.project)
        self._refresh_save_status()
        self.statusBar().showMessage(f"Saved {path.name}")

    def _stamp_board_identity(self) -> None:
        """Save writes the board path and the stackup table, even when those widgets did not move."""
        if self.board is None or self.board_path is None:
            return
        if self.project_path is not None:
            self.project.board = board_reference(self.project_path, self.board_path)
        else:
            self.project.board = self.board_path.name
        self.project.stackup = stackup_payload(self.board.stackup)

    def _sim_home(self) -> Path | None:
        """Folder whose ``.sim`` holds this project's results.

        A saved project uses the folder that contains the project file. A board
        opened with no project file still reads ``.sim`` beside that board.
        """
        if self.project_path is not None:
            return self.project_path.parent
        if self.board_path is not None:
            return self.board_path.parent
        return None

    def _project_owns_copy(self) -> bool:
        """A project folder keeps its own board copy. A json beside the board does not."""
        return self.project_path is not None and not self._legacy_beside_board()

    def _legacy_beside_board(self) -> bool:
        if self.project_path is None or self.board_path is None:
            return False
        return self.project_path.resolve() == project_file_for(self.board_path).resolve()

    def _results_on_disk(self) -> bool:
        home = self._sim_home()
        if home is None:
            return False
        return (home / ".sim" / "current" / "results.npz").is_file() or (home / ".sim" / "pdn" / "result.npz").is_file()

    def _ensure_project_folder(self) -> bool:
        """A run writes into the project folder. Ask for one when this board has no project file yet."""
        if self.project_path is not None and self.project_path.is_file():
            return True
        self.statusBar().showMessage("Save the project before running. Results go in the project folder.")
        self.save_project_as()
        if self.project_path is None or not self.project_path.is_file():
            self.statusBar().showMessage("Save the project before running. Results go in the project folder.")
            return False
        return True
