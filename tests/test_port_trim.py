"""An in-plane port laid onto both pads keeps its resistor across the gap only."""

import pytest

from pcb_simulator.board import Board, CopperPoly, StackLayer, assign_stackup_z
from pcb_simulator.model.crop import CropSettings
from pcb_simulator.model.mesh import MeshSettings, PortBox
from pcb_simulator.sim.job import prepare


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _loop_board() -> Board:
    board = Board(thickness_mm=0.8)
    board.stackup = [
        StackLayer("F.Cu", "copper", 0.035),
        StackLayer("core", "dielectric", 0.73, eps_r=4.5),
        StackLayer("B.Cu", "copper", 0.035),
    ]
    assign_stackup_z(board.stackup)
    board.outline = _rect(-2.0, -7.0, 7.0, 8.0)
    board.copper = [
        CopperPoly(_rect(0.0, -5.0, 0.4, 0.3), "F.Cu", "B", "trace", feature_mm=0.4),
        CopperPoly(_rect(0.0, 0.57, 0.4, 6.0), "F.Cu", "A", "trace", feature_mm=0.4),
        CopperPoly(_rect(0.0, -5.0, 5.0, -4.6), "F.Cu", "A", "trace", feature_mm=0.4),
        CopperPoly(_rect(0.0, 5.6, 5.0, 6.0), "F.Cu", "A", "trace", feature_mm=0.4),
        CopperPoly(_rect(4.6, -5.0, 5.0, 6.0), "F.Cu", "A", "trace", feature_mm=0.4),
    ]
    return board


def _prepare(board, port, **kwargs):
    return prepare(
        board,
        CropSettings(mode="outline", reference_net="B"),
        [port],
        MeshSettings(f_max_hz=2e9, boundary="mur"),
        **kwargs,
    )


def test_port_over_both_pads_is_trimmed_to_the_gap():
    board = _loop_board()
    z = board.layer_z("F.Cu")
    port = PortBox("P1", 50.0, "y", start=(0.0, 0.1, z), stop=(0.2, 0.9, z), net="A", reference_net="B")
    job, mesh, _warnings = _prepare(board, port)
    start, stop = job["ports"][0]["start"], job["ports"][0]["stop"]
    lo, hi = sorted((start[1], stop[1]))
    assert lo >= 0.3 - 0.2 and hi <= 0.57 + 0.2
    assert all(not (lo < y < hi) for y in (0.2, 0.8))
    assert hi - lo < 0.5
    landings = [m for m in job["metals"] if m["priority"] == 3 and m["z"] == pytest.approx(z)]
    assert len(landings) == 2
    spans = sorted((min(p[1] for p in m["polygon"]), max(p[1] for p in m["polygon"])) for m in landings)
    assert spans[0][1] == pytest.approx(lo)
    assert spans[1][0] == pytest.approx(hi)


def test_landing_strips_become_lossy_foil():
    board = _loop_board()
    z = board.layer_z("F.Cu")
    port = PortBox("P1", 50.0, "y", start=(0.0, 0.1, z), stop=(0.2, 0.9, z), net="A", reference_net="B")
    job, _mesh, _warnings = _prepare(board, port)
    assert all("thickness_m" in m for m in job["metals"])


def test_port_already_in_the_gap_is_unchanged():
    board = _loop_board()
    z = board.layer_z("F.Cu")
    port = PortBox("P1", 50.0, "y", start=(0.0, 0.4, z), stop=(0.2, 0.6, z), net="A", reference_net="B")
    job, _mesh, _warnings = _prepare(board, port)
    assert sorted((job["ports"][0]["start"][1], job["ports"][0]["stop"][1])) == pytest.approx([0.4, 0.6])
    assert not [m for m in job["metals"] if m["priority"] == 3]


def test_vertical_port_is_not_trimmed():
    board = _loop_board()
    top = board.layer_z("F.Cu")
    bottom = board.layer_z("B.Cu")
    port = PortBox("P1", 50.0, "z", start=(0.0, 2.0, bottom), stop=(0.2, 2.2, top), net="A", reference_net="B")
    job, _mesh, _warnings = _prepare(board, port)
    assert job["ports"][0]["exc_dir"] == "z"
    assert not [m for m in job["metals"] if m["priority"] == 3]
