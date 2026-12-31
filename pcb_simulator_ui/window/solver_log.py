"""The Solver log dock: solver lines, board notes, placement failures."""

from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor

from pcb_simulator.board.defaults import assumed_stackup_ui_note


class SolverLogMixin:
    """The Solver log dock: solver lines, board notes, placement failures."""

    def _log_dock(self):
        from PySide6.QtWidgets import QDockWidget

        dock = QDockWidget("Solver log", self)
        self.log.setMinimumHeight(48)
        dock.setWidget(self.log)
        self._solver_dock = dock
        return dock

    def _placement_failed(self, reason: str) -> None:
        """Status bar, solver log, and the terminal the app was launched from."""
        text = reason.strip() or "That could not be placed."
        print(text, file=sys.stderr, flush=True)
        self._log_line(text, "error")
        self.statusBar().showMessage(text)

    def _log_line(self, text: str, kind: str = "solver") -> None:
        """Append one log entry. Board notes are amber, app lines blue, problems red."""
        lines = [line for line in str(text).splitlines() if line.strip()]
        if not lines:
            return
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = self._log_format(kind)
        for line in lines:
            if self.log.document().characterCount() > 1:
                cursor.insertBlock()
            cursor.insertText(line, fmt)
        self.log.setTextCursor(cursor)
        self.log.ensureCursorVisible()

    def _prepend_log(self, text: str, kind: str) -> int:
        """Insert lines at the top of the solver log. Returns how many blocks were added."""
        lines = [line for line in str(text).splitlines() if line.strip()]
        if not lines:
            return 0
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        payload = "\n".join(lines)
        if self.log.toPlainText().strip():
            payload += "\n"
        cursor.insertText(payload, self._log_format(kind))
        self.log.moveCursor(QTextCursor.MoveOperation.Start)
        return len(lines)

    def _log_format(self, kind: str) -> QTextCharFormat:
        fmt = QTextCharFormat()
        color = {"board": "#8a5a00", "app": "#1f4e79", "error": "#9b2c2c"}.get(kind)
        if color:
            fmt.setForeground(QColor(color))
        return fmt

    def _clear_board_log(self) -> None:
        count = self._board_log_lines
        self._board_log_lines = 0
        if count <= 0:
            return
        cursor = self.log.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start)
        cursor.movePosition(QTextCursor.MoveOperation.NextBlock, QTextCursor.MoveMode.KeepAnchor, count)
        cursor.removeSelectedText()

    def _log_board_notes(self) -> None:
        """Put the board's own notes at the top of the solver log."""
        self._clear_board_log()
        if self.board is None:
            return
        if self.board.assumed_stackup:
            notes = [assumed_stackup_ui_note(self.board.thickness_mm)]
        else:
            notes = list(self.board.warnings[:4])
        if not notes:
            return
        self._board_log_lines = self._prepend_log("\n".join(notes), "board")
