"""Desktop window: open a board, attach lumped ports, run openEMS.

``MainWindow`` is the mixins in ``pcb_simulator/window``, one per feature.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QThread
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QLabel, QMainWindow, QPlainTextEdit, QSplitter

from pcb_simulator.model.mesh import Mesh
from pcb_simulator.project import Project
from .view.board_view import BoardView
from .view.results import ResultsView
from .view.widgets import FitLabel
from .window.panes import PanesMixin
from .window.commands import CommandsMixin
from .window.solver_log import SolverLogMixin
from .window.tools import ToolsMixin
from .window.unsaved import UnsavedMixin
from .window.project_open import ProjectOpenMixin
from .window.project_save import ProjectSaveMixin
from .window.project_sync import ProjectSyncMixin
from .window.region import RegionMixin
from .window.stackup import StackupMixin
from .window.ports import PortsMixin
from .window.selection import SelectionMixin
from .window.pairs import PairsMixin
from .window.run_settings import RunSettingsMixin
from .window.measure import MeasureMixin
from .window.mesh_preview import MeshPreviewMixin
from .window.pdn_fields import PdnFieldsMixin
from .window.pdn_clicks import PdnClicksMixin
from .window.pdn_run import PdnRunMixin
from .window.s_run import SParamRunMixin
from .window.solver_run import SolverRunMixin
from .window.export import ExportMixin


class MainWindow(
    PanesMixin,
    CommandsMixin,
    SolverLogMixin,
    ToolsMixin,
    UnsavedMixin,
    ProjectOpenMixin,
    ProjectSaveMixin,
    ProjectSyncMixin,
    RegionMixin,
    StackupMixin,
    PortsMixin,
    SelectionMixin,
    PairsMixin,
    RunSettingsMixin,
    MeasureMixin,
    MeshPreviewMixin,
    PdnFieldsMixin,
    PdnClicksMixin,
    PdnRunMixin,
    SParamRunMixin,
    SolverRunMixin,
    ExportMixin,
    QMainWindow,
):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PCB Simulator")
        self.resize(1400, 860)
        self.board = None
        self.board_path: Path | None = None
        self.project_path: Path | None = None
        self.project = Project()
        self.mesh: Mesh | None = None
        self._process: QProcess | None = None
        self._prep: QProcess | None = None
        self._prep_request: Path | None = None
        self._prep_cancelled = False
        self._prep_text = ""
        self._prep_buf = ""
        self._stdout_buf = ""
        self._job_dir: Path | None = None
        self._two_click: tuple[float, float, str] | None = None
        self._part_anchor = None
        self._terminal_anchor = None
        self._pdn_thread: QThread | None = None
        self._pdn_result = None
        self._job_kind = "si"
        self._want_field = False
        self._filling = False
        self._saved_fingerprint: str | None = None
        self._save_quiet = False
        self._checking_save = False
        self.save_state = QLabel("")
        self.save_state.setToolTip(
            "Whether this project matches its .pcbsim.json. "
            "Ctrl+S writes that file. The original board file is not modified."
        )
        self.statusBar().addPermanentWidget(self.save_state)
        self._splitter: QSplitter | None = None
        self._splitter_dragged = False
        self._applying_sizes = False
        self._results_open = True
        self._layers_open = True
        self._solver_dock = None
        self._log_sized = False
        self._board_log_lines = 0
        self._probe_spec = None

        self.view = BoardView()
        self.results = ResultsView()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)
        self.preflight = FitLabel("Open a KiCad board, an IPC-2581 file, or an ODB++ folder or archive.")
        self._build_commands()
        self._build_panels()
        self.view.status_text.connect(self.statusBar().showMessage)
        self.view.crop_rect.connect(self._on_crop_rect)
        self.view.pad_clicked.connect(self._on_pad_clicked)
        self.view.copper_clicked.connect(self._on_copper_clicked)
        self.view.net_picked.connect(self._highlight_net)
        self.view.measure_clicked.connect(self._on_measure)
        self.view.component_picked.connect(self._on_component_picked)
        self.results.tdr_probe.connect(self._on_tdr_probe)
        self._delete_shortcuts = []
        for widget in (self.view, self.port_list):
            shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), widget)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(self._delete_selected)
            self._delete_shortcuts.append(shortcut)
        self.results.eps_eff_changed.connect(self._on_eps_eff)
        self.results.export_csv_requested.connect(self.export_csv)
        self.results.export_pdn_requested.connect(self.export_pdn_csv)
        self.results.overlay_changed.connect(self._on_overlay)
        self._show_save_status(None)
        self.statusBar().showMessage("Open a KiCad, IPC-2581, or ODB++ board to start.")

    def _build_panels(self) -> None:
        """Widgets per feature, then the shelf lays them out on its tabs."""
        self._build_region_controls()
        self._build_port_controls()
        self._build_run_settings()
        from .view.shelf import assemble_shelf

        assemble_shelf(self)
        self._connect_pdn_settings()
