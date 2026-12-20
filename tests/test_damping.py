"""Damping keeps a cut-off record finite and passive, and leaves a settled one alone."""

from pathlib import Path

import numpy as np
import pytest

from pcb_simulator.calc.load import load_results
from pcb_simulator.extrapolate.early_stop import ProbeSet
from pcb_simulator.sim.results_file import save_results
from pcb_simulator.sim.stop.crossing import round_trip_s
from pcb_simulator.sim.stop.damping import FRACTION, damp, describe, sigmas

from test_extrapolate import FC, R0, _coil_response, _write, _z

PROBES = ProbeSet(["port_ut_1"], ["port_it_1"])


def _coil_folder(path: Path, t_end: float) -> None:
    t, u, i = _coil_response(t_end)
    _write(path / "port_ut_1", t, u)
    _write(path / "port_it_1", t, i)


def _z_from(column: np.ndarray) -> np.ndarray:
    s = column[:, 0]
    return R0 * (1 + s) / (1 - s)


def test_a_cut_ring_stays_passive_and_close_off_resonance(tmp_path: Path):
    freq = np.linspace(FC / 80, FC, 80)
    _coil_folder(tmp_path, 120e-9)
    t, u, i = _coil_response(120e-9)
    raw = _z(t, u, i, freq)
    t_full, u_full, i_full = _coil_response(3.0e-6)
    truth = _z(t_full, u_full, i_full, freq)
    found = damp(tmp_path, PROBES, freq, np.array([R0]), 0, 2e-9)
    assert found is not None
    z = _z_from(found.column)
    assert raw.real.min() < -0.05 * np.abs(raw).max()
    assert z.real.min() > -0.01 * np.abs(z).max()
    off = (freq > 40e6) & (np.abs(freq - 1 / (2 * np.pi * np.sqrt(2.8e-6 * 2.3e-12))) > 15e6)
    assert np.max(np.abs(z[off] - truth[off]) / np.abs(truth[off])) < 0.1


def test_a_settled_record_is_left_alone(tmp_path: Path):
    _coil_folder(tmp_path, 3.0e-6)
    assert damp(tmp_path, PROBES, np.array([13.56e6]), np.array([R0]), 0, 2e-9) is None


def test_damping_is_capped_by_frequency_and_round_trip():
    freq = np.array([1e6, 1e8, 1e9])
    sigma = sigmas(freq, 1e12, 1e-9)
    assert sigma[0] == pytest.approx(FRACTION * 2 * np.pi * 1e6)
    assert sigma[2] == pytest.approx(FRACTION / 1e-9)
    assert sigmas(freq, 10.0, None) == pytest.approx(np.full(3, 10.0))


def test_round_trip_follows_the_route_and_the_slowest_dielectric():
    job = {"route_mm": 150.0, "materials": [{"eps_r": 4.0}], "mesh": {"x": [0, 1], "y": [0, 1], "z": [0, 1]}}
    assert round_trip_s(job) == pytest.approx(2 * 0.15 / (299_792_458.0 / 2.0))


def test_the_log_names_the_band_the_record_cannot_cover(tmp_path: Path):
    freq = np.linspace(FC / 80, FC, 80)
    _coil_folder(tmp_path, 120e-9)
    found = damp(tmp_path, PROBES, freq, np.array([R0]), 0, None)
    assert found is not None
    text = describe("P1", found, freq)
    assert text.startswith("P1 did not settle")
    assert "TDR is not damped" in text


def test_results_keep_the_undamped_matrix_for_the_tdr(tmp_path: Path):
    freq = np.array([1e6, 2e6])
    S = np.full((2, 1, 1), 0.1 + 0j)
    raw = np.full((2, 1, 1), 0.9 + 0j)
    save_results(tmp_path, freq, S, np.array([50.0]), ["P1"], False, {}, raw)
    loaded = load_results(tmp_path / "results.npz")
    assert loaded["S"][0, 0, 0] == pytest.approx(0.1)
    assert loaded["S_tdr"][0, 0, 0] == pytest.approx(0.9)
    save_results(tmp_path, freq, S, np.array([50.0]), ["P1"], True, {})
    assert load_results(tmp_path / "results.npz")["S_tdr"][0, 0, 0] == pytest.approx(0.1)
