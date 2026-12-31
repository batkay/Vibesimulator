"""Z tab: Re and Im of Z, or Zdiff and Zcc for a pair."""

from __future__ import annotations

import numpy as np

from pcb_simulator.calc.differential import mixed_mode_networks
from pcb_simulator.calc.z_parameters import z_matrix


class ZPageMixin:
    """Draws the impedance matrix against frequency."""

    def _impedance(self, ax, ntwk, freq_ghz, _index: int) -> None:
        z = z_matrix(ntwk)
        n = z.shape[1]
        for i in range(n):
            for j in range(n):
                if not self._want(i, j):
                    continue
                self._data(ax, freq_ghz, np.real(z[:, i, j]), label=f"Re Z{i + 1}{j + 1}")
                self._data(ax, freq_ghz, np.imag(z[:, i, j]), linestyle="--", label=f"Im Z{i + 1}{j + 1}")
        self._style_or_empty(ax, "Frequency (GHz)", "Impedance (Ω)")

    def _differential_z(self, ax, freq_ghz, resolved) -> None:
        _pair, positive, negative = resolved
        diff, common = mixed_mode_networks(self.displayed_network(), positive, negative)
        if self._want_diff("Sdd"):
            z = z_matrix(diff)[:, 0, 0]
            self._data(ax, freq_ghz, np.real(z), label="Re Zdiff")
            self._data(ax, freq_ghz, np.imag(z), linestyle="--", label="Im Zdiff")
        if self._want_diff("Scc"):
            zc = z_matrix(common)[:, 0, 0]
            self._data(ax, freq_ghz, np.real(zc), label="Re Zcc")
            self._data(ax, freq_ghz, np.imag(zc), linestyle="--", label="Im Zcc")
        self._style_or_empty(ax, "Frequency (GHz)", "Impedance (Ω)")
