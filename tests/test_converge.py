"""Stop ``converged`` ends a run once every S entry has settled, and not before."""

from pathlib import Path

import numpy as np

from pcb_simulator.extrapolate.early_stop import ProbeSet, pulse_end_s
from pcb_simulator.sim.source import source_hz, source_hz_for
from pcb_simulator.sim.stop import converge

from test_extrapolate import FC, R0, _coil_response, _write

PROBES = ProbeSet(["port_ut_1"], ["port_it_1"])
FREQ = np.linspace(FC / 80, FC, 80)


def _coil_folder(path: Path, t_end: float) -> Path:
    t, u, i = _coil_response(t_end)
    _write(path / "port_ut_1", t, u)
    _write(path / "port_it_1", t, i)
    return path


def _check(path: Path):
    return converge.check(path, PROBES, FREQ, np.array([R0]), 0, pulse_end_s(FC))


def test_a_decayed_coil_has_settled(tmp_path: Path):
    found = _check(_coil_folder(tmp_path, 3.0e-6))
    assert found is not None and found.settled
    assert found.band is None
    assert "Converged at" in converge.describe(found)


def test_a_cut_coil_is_still_moving_at_low_frequency(tmp_path: Path):
    found = _check(_coil_folder(tmp_path, 120e-9))
    assert found is not None and not found.settled
    assert found.band is not None and found.band[0] < 10e6
    assert "Not converged yet" in converge.progress(found)


def test_a_record_inside_the_pulse_cannot_be_judged(tmp_path: Path):
    assert _check(_coil_folder(tmp_path, pulse_end_s(FC) * 1.05)) is None


def test_the_watcher_aborts_a_settled_run_and_finish_cleans_up(tmp_path: Path):
    _coil_folder(tmp_path, 3.0e-6)
    lines = []
    watch = converge.ConvergeWatch(tmp_path, PROBES, FREQ, np.array([R0]), 0, FC, log=lines.append, poll_s=0.01)
    watch.start()
    watch._thread.join(timeout=30)
    assert (tmp_path / "ABORT").exists()
    assert watch.result is not None
    assert converge.finish(watch, False) is True
    assert not (tmp_path / "ABORT").exists()
    assert any("Converged at" in line for line in lines)


def test_finish_reports_a_run_that_hit_the_cap(tmp_path: Path):
    _coil_folder(tmp_path, 120e-9)
    lines = []
    watch = converge.ConvergeWatch(tmp_path, PROBES, FREQ, np.array([R0]), 0, FC, log=lines.append, poll_s=60)
    watch.start()
    assert converge.finish(watch, False) is False
    assert not any(line.startswith("Did not converge") for line in lines)
    converge.report_unsettled(watch)
    assert any(line.startswith("Did not converge") for line in lines)
    assert converge.finish(None, None) is None


def test_only_the_pdn_energy_stop_skips_the_watcher(tmp_path: Path):
    assert converge.begin({"stop": "energy"}, tmp_path, PROBES, FREQ, [R0], 0) is None
    watch = converge.begin({"stop": "converged", "f_max_hz": FC, "source_hz": FC}, tmp_path, PROBES, FREQ, [R0], 0)
    assert watch is not None
    watch.stop()


def test_the_source_is_wider_than_f_max_up_to_the_mesh_frequency():
    assert source_hz_for(100e6, 5e9) == 500e6
    assert source_hz_for(2e9, 5e9) == 5e9
    assert source_hz_for(8e9, 5e9) == 8e9
    assert source_hz({"f_max_hz": 100e6}) == 100e6
    assert source_hz({"f_max_hz": 100e6, "source_hz": 500e6}) == 500e6
