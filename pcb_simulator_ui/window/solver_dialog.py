"""Settings → Solver Python: the interpreter that runs openEMS, and the cell-count gates."""

from __future__ import annotations

from PySide6.QtCore import QProcess
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from .solver_process import _settings


WARN_CELLS_DEFAULT = 2_000_000


CONFIRM_CELLS_DEFAULT = 8_000_000


SOLVER_HELP = (
    "openEMS is not bundled with this app. Install it into a Python environment "
    "and choose that interpreter. The window and the solver do not have to use the same Python.\n\n"
    "    python -m pip install openEMS CSXCAD\n\n"
    "Wheels are built for specific Python versions, so use the version the wheel supports. "
    "Test import runs import openEMS and import CSXCAD in the interpreter above. "
    "This app does not download openEMS."
)


class SolverDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Solver Python")
        self.setMinimumWidth(520)
        settings = _settings()
        self.path = QLineEdit(str(settings.value("solver_python", "") or ""))
        self.path.setPlaceholderText(r"C:\Path\to\python.exe")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.path, 1)
        row.addWidget(browse)
        self.warn = QSpinBox()
        self.warn.setRange(10_000, 100_000_000)
        self.warn.setSingleStep(100_000)
        self.warn.setValue(int(settings.value("warn_cells", WARN_CELLS_DEFAULT)))
        self.confirm = QSpinBox()
        self.confirm.setRange(10_000, 200_000_000)
        self.confirm.setSingleStep(100_000)
        self.confirm.setValue(int(settings.value("confirm_cells", CONFIRM_CELLS_DEFAULT)))
        self.result = QLabel("")
        self.result.setWordWrap(True)
        test = QPushButton("Test import")
        test.clicked.connect(self._test)
        form = QFormLayout()
        form.addRow("Interpreter", row)
        form.addRow("Warn above (cells)", self.warn)
        form.addRow("Confirm above (cells)", self.confirm)
        help_label = QLabel(SOLVER_HELP)
        help_label.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(help_label)
        layout.addLayout(form)
        layout.addWidget(test)
        layout.addWidget(self.result)

        layout.addWidget(buttons)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Solver Python", self.path.text(), "Python (python.exe python)")
        if path:
            self.path.setText(path)

    def _test(self) -> None:
        program = self.path.text().strip()
        if not program:
            self.result.setText("Choose a Python interpreter first.")
            return
        proc = QProcess(self)
        proc.start(program, ["-c", "import openEMS, CSXCAD; print('openEMS import ok')"])
        if not proc.waitForStarted(5000):
            self.result.setText("Could not start that interpreter.")
            return
        proc.waitForFinished(20000)
        out = bytes(proc.readAllStandardOutput()).decode("utf-8", "replace")
        err = bytes(proc.readAllStandardError()).decode("utf-8", "replace")
        if proc.exitCode() == 0:
            self.result.setText(out.strip() or "openEMS import ok")
        else:
            self.result.setText((err or out or "import failed").strip())

    def _save(self) -> None:
        settings = _settings()
        settings.setValue("solver_python", self.path.text().strip())
        settings.setValue("warn_cells", self.warn.value())
        settings.setValue("confirm_cells", self.confirm.value())
        self.accept()
