"""The openEMS model builds from a job. Nothing is timestepped."""

from pathlib import Path

import pytest

from pcb_simulator.importers import load_board
from pcb_simulator.model.crop import CropSettings
from pcb_simulator.model.mesh import MeshSettings
from pcb_simulator.model.ports import vertical_port_on_pad
from pcb_simulator.pdn.circuit import PdnPart
from pcb_simulator.sim.job import pdn_mesh_settings, prepare, prepare_pdn

from test_pdn_field import SIGMA, _board, _terminals

pytest.importorskip("openEMS")
pytest.importorskip("CSXCAD")

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "microstrip_50ohm.kicad_pcb"


def test_signal_job_builds_one_port_per_job_port():
    from pcb_simulator.sim.build import build

    board = load_board(EXAMPLE)
    ports = []
    for pad in board.pads:
        ports.append(vertical_port_on_pad(board, pad, "GND", ports))
    job, _mesh, _warnings = prepare(
        board, CropSettings(mode="outline", reference_net="GND"), ports, MeshSettings(f_max_hz=5e9, boundary="mur")
    )
    _fdtd, built = build(job, 0)
    assert len(built) == len(job["ports"]) == 2


def test_pdn_job_builds_parts_short_and_vias():
    from pcb_simulator.sim.build import build

    vrm, load = _terminals()
    cap = PdnPart("C1", 2.0, 0.4, "PWR", 2.0, 0.8, "GND", r_ohm=0.01, l_nh=1.0, c_nf=100.0, layer_a="F.Cu", layer_b="B.Cu")
    job, _mesh, _warnings = prepare_pdn(
        _board(), CropSettings(mode="outline", reference_net="GND"), "PWR", "GND",
        vrm, [load], [cap], pdn_mesh_settings(1e9, signal=False), SIGMA,
    )
    assert job["elements"] and job["shorts"] and job["vias"]
    _fdtd, built = build(job, 0)
    assert len(built) == len(job["ports"])
