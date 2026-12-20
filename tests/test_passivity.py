import numpy as np

from pcb_simulator.calc.passivity import active_band, negative_resistance


def _s_of(z, z0=50.0):
    z = np.asarray(z, dtype=complex)
    return ((z - z0) / (z + z0)).reshape(-1, 1, 1)


def test_a_lossless_reciprocal_two_port_is_passive():
    freq = np.linspace(1e6, 1e9, 5)
    s = np.zeros((5, 2, 2), dtype=complex)
    s[:, 0, 1] = s[:, 1, 0] = np.exp(-1j * freq / 1e8)
    assert np.all(negative_resistance(s, np.array([50.0, 50.0])) > -1e-9)
    assert active_band(freq, s, np.array([50.0, 50.0])) is None


def test_rounding_on_a_lossless_coil_is_not_flagged():
    freq = np.array([1e7, 1.356e7])
    s = _s_of([-1.12 + 179.3j, -3.7 + 246.3j])
    assert active_band(freq, s, np.array([50.0])) is None


def test_negative_re_z11_beyond_five_percent_is_an_active_band():
    freq = np.array([1e6, 2e6, 3e6, 4e6])
    s = _s_of([10 + 5j, -40e3 + 50e3j, -2000 + 1000j, 2 + 400j])
    assert active_band(freq, s, np.array([50.0])) == (2e6, 3e6)
