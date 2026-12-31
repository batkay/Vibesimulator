"""Project files and the window for an ODB++ folder."""

import os
from pathlib import Path

import pytest


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _demo_job(root: Path) -> None:
    _write(
        root / "matrix" / "matrix",
        """
UNITS=MM
STEP {
    COL=1
    NAME=pcb
}
LAYER {
    ROW=1
    CONTEXT=BOARD
    TYPE=SIGNAL
    NAME=top
    POLARITY=POSITIVE
}
LAYER {
    ROW=2
    CONTEXT=BOARD
    TYPE=DIELECTRIC
    NAME=core
    POLARITY=POSITIVE
}
LAYER {
    ROW=3
    CONTEXT=BOARD
    TYPE=SIGNAL
    NAME=bottom
    POLARITY=POSITIVE
}
LAYER {
    ROW=4
    CONTEXT=BOARD
    TYPE=DRILL
    NAME=drill
    POLARITY=POSITIVE
    START_NAME=top
    END_NAME=bottom
}
""",
    )
    _write(
        root / "steps" / "pcb" / "profile",
        """
U MM
S P 0
OB 0 0 I
OS 10 0
OS 10 5
OS 0 5
OS 0 0
OE
SE
""",
    )
    _write(
        root / "steps" / "pcb" / "layers" / "top" / "features",
        """
U MM
$0 r600
$1 rect1000x400
L 1 1 4 1 0 P 0
P 6 2 1 P 0 0
""",
    )
    _write(
        root / "steps" / "pcb" / "layers" / "drill" / "features",
        """
U MM
$0 r300
P 6 2 0 P 0 0
""",
    )
    _write(
        root / "steps" / "pcb" / "layers" / "core" / "attrlist",
        """
.dielectric_constant=4.2
.loss_tangent=0.015
.layer_thickness=1.5
""",
    )
    _write(
        root / "steps" / "pcb" / "eda" / "data",
        """
LYR top bottom drill
NET GND
SNT TRC
FID C 0 0
NET SIG
FID C 0 1
""",
    )


def test_project_file_sits_beside_an_odb_folder(tmp_path: Path):
    pytest.importorskip("PySide6")
    from pcb_simulator_ui.window.project_paths import project_file_for
    from pcb_simulator.project import board_path_for, save_project, Project

    folder = tmp_path / "job"
    folder.mkdir()
    assert project_file_for(folder) == tmp_path / "job.pcbsim.json"
    assert project_file_for(tmp_path / "board.zip") == tmp_path / "board.pcbsim.json"
    project = Project(board=folder.name)
    save_project(tmp_path / "job.pcbsim.json", project)
    assert board_path_for(tmp_path / "job.pcbsim.json", project) == folder.resolve()


def test_window_opens_an_odb_folder(tmp_path: Path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from pcb_simulator_ui.app import MainWindow

    QApplication.instance() or QApplication([])
    root = tmp_path / "job"
    _demo_job(root)
    window = MainWindow()
    window.open_board(root)
    assert window.board is not None
    assert window.board.pads
    window.save_into(tmp_path / "proj")
    project = window.project_path
    assert project == tmp_path / "proj" / "proj.pcbsim.json"
    assert project.is_file()
    copy = tmp_path / "proj" / "board" / "job"
    assert copy.is_dir()
    again = MainWindow()
    again.open_project(project)
    assert again.board is not None
    assert again.board_path == copy.resolve()
    assert again.board.pads[0].net == "SIG"
    window.close()
    again.close()
