"""Tail extrapolation on a coil whose full response is known."""

from pathlib import Path

import numpy as np
import pytest

from pcb_simulator.extrapolate.early_stop import ProbeSet, TailWatch, agreement, extend, predict, pulse_end_s, read_probe
from pcb_simulator.extrapolate import run_hook
from pcb_simulator.extrapolate.tail_fit import continue_record, fit_tail
FC = 100e6
L, C, RS, R0 = 2.8e-6, 2.3e-12, 0.7, 50.0
SAMPLE = 1.25e-9


def _coil_response(t_end: float):
    """Port voltage and current of the coil on a 50 ohm lumped port, sampled like openEMS."""
    dt = 1e-11
    n = 1 << int(np.ceil(np.log2(3.2e-6 / dt)))
    t = np.arange(n) * dt
    t0, w = 9 / (2 * np.pi * FC), 3 / (2 * np.pi * FC)
    vs = np.exp(-(((t - t0) / w) ** 2))
    f = np.fft.rfftfreq(n, dt)
    jw = 2j * np.pi * f
    with np.errstate(divide="ignore", invalid="ignore"):
        zl = 1 / (1 / (RS + jw * L) + jw * C)
    zl[0] = RS
    current = np.fft.rfft(vs) / (R0 + zl)
    u = np.fft.irfft(current * zl, n)
    i = np.fft.irfft(current, n)
    step = int(round(SAMPLE / dt))
    keep = slice(0, int(t_end / dt) + 1, step)
    return t[keep], u[keep], i[keep]


def _z(t, u, i, freq, t_i=None):
    t_i = t if t_i is None else t_i
    return (np.exp(-2j * np.pi * np.outer(freq, t)) @ u) / (np.exp(-2j * np.pi * np.outer(freq, t_i)) @ i)


def _write(path: Path, t, y):
    lines = ["% probe", "% t/s\tvalue", *(f"{a:.12e}\t{b:.12e}" for a, b in zip(t, y))]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_matrix_pencil_continues_a_damped_sum():
    n = np.arange(400)
    y = 3.0 * 0.99**n + 0.5 * (0.995**n) * np.cos(0.3 * n + 0.2)
    model = fit_tail(y[:200])
    assert model is not None
    assert model.predict(200, 200) == pytest.approx(y[200:], abs=1e-8)
    assert continue_record(y[:200], 0, model).size > 200


def test_a_growing_or_empty_tail_is_not_continued():
    assert fit_tail(np.zeros(3)) is None
    grow = fit_tail(1.01 ** np.arange(100))
    assert grow is None or grow.slowest() < 1.0


def test_cut_record_plus_fit_matches_the_full_coil(tmp_path: Path):
    freq = np.array([2e6, 13.56e6, 30e6])
    t_full, u_full, i_full = _coil_response(3.0e-6)
    truth = _z(t_full, u_full, i_full, freq)
    t, u, i = _coil_response(150e-9)
    cut = _z(t, u, i, freq)
    _write(tmp_path / "port_ut_1", t, u)
    _write(tmp_path / "port_it_1", t, i)
    probes = ProbeSet(["port_ut_1"], ["port_it_1"])
    after = pulse_end_s(FC)
    short = predict(tmp_path, probes, freq, np.array([R0]), 0, after, 0.5)
    long = predict(tmp_path, probes, freq, np.array([R0]), 0, after, 0.8)
    assert short is not None and long is not None
    found = agreement(short[0], long[0], 0, freq)
    assert found.coverage == 1.0
    out = extend(tmp_path, probes, FC)
    assert out is not None
    te, ue = read_probe(out / "port_ut_1")
    ti, ie = read_probe(out / "port_it_1")
    extended = _z(te, ue, ie, freq, ti)
    assert np.abs(extended - truth) / np.abs(truth) == pytest.approx(np.zeros(3), abs=0.01)
    assert np.max(np.abs(cut - truth) / np.abs(truth)) > 0.05
    assert read_probe(tmp_path / "port_ut_1")[0].size == t.size


def test_watch_writes_abort_once_two_polls_agree(tmp_path: Path):
    t, u, i = _coil_response(150e-9)
    _write(tmp_path / "port_ut_1", t, u)
    _write(tmp_path / "port_it_1", t, i)
    lines = []
    watch = TailWatch(
        tmp_path,
        ProbeSet(["port_ut_1"], ["port_it_1"]),
        np.linspace(FC / 40, FC, 40),
        np.array([R0]),
        0,
        FC,
        log=lines.append,
        poll_s=0.01,
    )
    watch.start()
    for _ in range(500):
        if (tmp_path / "ABORT").exists():
            break
        watch._stop.wait(0.01)
    watch.stop()
    assert (tmp_path / "ABORT").exists()
    assert watch.result is not None
    assert lines and lines[0].startswith("Stopped early")


def test_watch_does_not_stop_on_the_pulse(tmp_path: Path):
    t, u, i = _coil_response(20e-9)
    _write(tmp_path / "port_ut_1", t, u)
    _write(tmp_path / "port_it_1", t, i)
    watch = TailWatch(tmp_path, ProbeSet(["port_ut_1"], ["port_it_1"]), np.array([13.56e6]), np.array([R0]), 0, FC)
    assert watch.check() is None


class _Port:
    U_filenames = ["port_ut_1"]
    I_filenames = ["port_it_1"]


def test_run_hook_is_off_for_the_pdn_energy_stop(tmp_path: Path):
    assert run_hook.begin({"f_max_hz": FC, "stop": "energy"}, tmp_path, [_Port()], np.array([13.56e6]), np.array([R0]), 0) is None
    assert run_hook.finish(None, tmp_path, False) == (tmp_path, False)


def test_run_hook_keeps_the_recorded_samples_when_the_fits_never_agree(tmp_path: Path):
    t, u, i = _coil_response(20e-9)
    _write(tmp_path / "port_ut_1", t, u)
    _write(tmp_path / "port_it_1", t, i)
    job = {"f_max_hz": FC, "stop": "converged"}
    watch = run_hook.begin(job, tmp_path, [_Port()], np.linspace(FC / 40, FC, 40), np.array([R0]), 0)
    path, finished = run_hook.finish(watch, tmp_path, False)
    assert path == tmp_path
    assert finished is False
    assert not (tmp_path / "tail").exists()


def test_run_hook_extends_a_record_that_agrees_at_its_end(tmp_path: Path):
    t, u, i = _coil_response(150e-9)
    _write(tmp_path / "port_ut_1", t, u)
    _write(tmp_path / "port_it_1", t, i)
    job = {"f_max_hz": FC, "stop": "converged"}
    watch = run_hook.begin(job, tmp_path, [_Port()], np.linspace(FC / 40, FC, 40), np.array([R0]), 0)
    (tmp_path / "ABORT").write_text("x", encoding="utf-8")
    path, finished = run_hook.finish(watch, tmp_path, False)
    assert path == tmp_path / "tail"
    assert finished is True
    assert not (tmp_path / "ABORT").exists()
    assert read_probe(path / "port_ut_1")[0].size > t.size


def test_run_hook_keeps_a_record_that_already_converged(tmp_path: Path):
    t, u, i = _coil_response(150e-9)
    _write(tmp_path / "port_ut_1", t, u)
    _write(tmp_path / "port_it_1", t, i)
    job = {"f_max_hz": FC, "stop": "converged"}
    watch = run_hook.begin(job, tmp_path, [_Port()], np.linspace(FC / 40, FC, 40), np.array([R0]), 0)
    watch.result = object()
    assert run_hook.finish(watch, tmp_path, True) == (tmp_path, True)
    assert not (tmp_path / "tail").exists()
