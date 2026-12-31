"""Saved / Unsaved state, the title star, and the close prompt."""

from __future__ import annotations

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import QMessageBox

from pcb_simulator.project import project_fingerprint


class UnsavedMixin:
    """Saved / Unsaved state, the title star, and the close prompt."""

    def _project_fingerprint_now(self):
        if self.board is None or self.board_path is None:
            return None
        self._pull_widgets()
        self._stamp_board_identity()
        return project_fingerprint(self.project)

    def _has_unsaved_changes(self, *, force: bool = False) -> bool:
        if not force and (self._save_quiet or self._filling):
            return False
        current = self._project_fingerprint_now()
        if current is None:
            return False
        saved = self._saved_fingerprint
        return saved is None or current != saved

    def _confirm_close_if_unsaved(self) -> bool:
        """Ask to save when the project fingerprint differs from disk. True means close."""
        if not self._has_unsaved_changes(force=True):
            return True
        name = self._project_label() or "this project"
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Save changes")
        box.setText("Save changes before closing?")
        box.setInformativeText(name)
        save = box.addButton("&Save", QMessageBox.ButtonRole.AcceptRole)
        discard = box.addButton("Don't &Save", QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton("&Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        if clicked == cancel:
            return False
        if clicked == discard:
            return True
        if clicked == save:
            self.save_project()
            return not self._has_unsaved_changes(force=True)
        return False

    def closeEvent(self, event) -> None:
        if not self._confirm_close_if_unsaved():
            event.ignore()
            return
        results = getattr(self, "results", None)
        if results is not None:
            results._dock_chart()
        for dialog in (
            getattr(self, "_s_dialog", None),
            getattr(self, "_pdn_dialog", None),
            getattr(self, "_nets_dialog", None),
            getattr(self, "_stack_dialog", None),
            *getattr(self, "_component_dialogs", ()),
        ):
            if dialog is not None:
                dialog.hide()
        prep = self._prep
        if prep is not None:
            try:
                prep.finished.disconnect(self._on_prepared)
            except (RuntimeError, TypeError):
                pass
            if prep.state() != QProcess.ProcessState.NotRunning:
                prep.kill()
        if self._process is not None:
            self._process.kill()
        thread = self._pdn_thread
        if thread is not None and thread.isRunning():
            thread.wait(3000)
        super().closeEvent(event)

    def _refresh_save_status(self) -> None:
        if self._save_quiet or self._filling or self._checking_save:
            return
        if self.board is None or self.board_path is None:
            self._show_save_status(None)
            return
        self._checking_save = True
        try:
            current = self._project_fingerprint_now()
        finally:
            self._checking_save = False
        saved = self._saved_fingerprint
        self._show_save_status("unsaved" if saved is None or current != saved else "saved")

    def _show_save_status(self, state: str | None) -> None:
        name = self._project_label()
        original = "The original board file is not modified."
        if state == "saved" and name:
            title = f"PCB Simulator — {name}"
            shown = name
            short = "Saved"
            if self._legacy_beside_board():
                note = (
                    "Saved. Ctrl+S writes the .pcbsim.json beside the board. "
                    "Save project as… starts a folder of its own. The KiCad file is not modified."
                )
            else:
                note = f"Saved. Ctrl+S writes the project folder. {original}"
        elif state == "unsaved" and name:
            title = f"PCB Simulator — {name}*"
            shown = f"{name}*"
            short = "Unsaved"
            if self.project_path is None:
                note = (
                    "Unsaved changes. Ctrl+S asks for a project folder and copies the board into it. "
                    f"{original}"
                )
            elif self._legacy_beside_board():
                note = (
                    "Unsaved changes. Ctrl+S writes the .pcbsim.json beside the board. "
                    "Save project as… starts a folder of its own. The KiCad file is not modified."
                )
            else:
                note = f"Unsaved changes. Ctrl+S writes the project folder. {original}"
        else:
            title = "PCB Simulator"
            shown = ""
            short = ""
            note = f"Open a board or a project. Save writes a project folder. {original}"
        self.setWindowTitle(title)
        self.save_state.setText(short)
        name_label = getattr(self, "file_project_name", None)
        if name_label is not None:
            name_label.setText(shown)
            name_label.setVisible(bool(shown))
        label = getattr(self, "file_save_state", None)
        if label is not None:
            label.setText(note)
        self._sync_file_actions()
        shelf = getattr(self, "_shelf", None)
        if shelf is not None:
            shelf._place_panel()

    def _remember_saved_project(self) -> None:
        """Treat the window, after it has loaded, as the saved copy when a project file is already there."""
        if self.project_path is None or not self.project_path.is_file():
            self._saved_fingerprint = None
            return
        self._pull_widgets()
        self._stamp_board_identity()
        self._saved_fingerprint = project_fingerprint(self.project)

    def _sync_file_actions(self) -> None:
        """Open board becomes Update board once a board is loaded. The File buttons follow the action text."""
        loaded = self.board is not None
        board = getattr(self, "_open_board_action", None)
        odb = getattr(self, "_open_odb_action", None)
        if board is not None:
            board.setText("Update board…" if loaded else "Open board…")
        if odb is not None:
            odb.setText("Update ODB++ folder…" if loaded else "Open ODB++ folder…")

    def _project_label(self) -> str:
        """Folder name for a project of its own, otherwise the board file name."""
        if self.board_path is None:
            return ""
        if self.project_path is not None and not self._legacy_beside_board():
            return self.project_path.parent.name
        return self.board_path.name
