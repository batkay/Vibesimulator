"""Keyboard shortcuts and the File actions the shelf turns into buttons."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut

from .solver_dialog import SolverDialog


class CommandsMixin:
    """Keyboard shortcuts and the File actions the shelf turns into buttons."""

    def _build_commands(self) -> None:
        """Shortcuts only. The shelf tabs are the one row of commands, so the menu bar stays hidden."""
        self.menuBar().hide()

        def command(text: str, slot, shortcut=None) -> QAction:
            item = QAction(text, self)
            item.triggered.connect(slot)
            if shortcut is not None:
                item.setShortcut(shortcut)
                self.addAction(item)
            return item

        self._open_board_action = command("Open board…", self._open_board_dialog, QKeySequence.Open)
        self._open_odb_action = command("Open ODB++ folder…", self._open_odb_folder_dialog)
        self._file_actions = [
            command("New project…", self._new_project_dialog),
            self._open_board_action,
            self._open_odb_action,
            command("Open project…", self._open_project_dialog),
            command("Save project", self.save_project, QKeySequence.Save),
            command("Save project as…", self.save_project_as),
            command("Export Touchstone…", self.export_touchstone),
            command("Export CSV…", self.export_csv),
            command("Export PDN CSV…", self.export_pdn_csv),
            command("Quit", self.close),
        ]
        command("S parameters", self.run_simulation, QKeySequence("Ctrl+R"))
        self._solver_action = command("Solver Python…", self._solver_dialog)
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.setContext(Qt.ShortcutContext.WindowShortcut)
        escape.activated.connect(self._on_escape)
        self._escape_shortcut = escape

    def _solver_dialog(self) -> None:
        SolverDialog(self).exec()
