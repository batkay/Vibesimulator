"""Magnitude and Phase tabs, single-ended and differential."""

from __future__ import annotations

import numpy as np

from pcb_simulator.calc.differential import differential_s


class SPageMixin:
    """Draws |S| in dB and the S phase in degrees."""

    def _magnitude(self, ax, ntwk, freq_ghz) -> None:
        s = np.asarray(ntwk.s)
        n = s.shape[1]
        for i in range(n):
            for j in range(n):
                if not self._want(i, j):
                    continue
                mag = 20 * np.log10(np.maximum(np.abs(s[:, i, j]), 1e-15))
                self._data(ax, freq_ghz, mag, label=f"|S{i + 1}{j + 1}|")
        self._style_or_empty(ax, "Frequency (GHz)", "Magnitude (dB)")

    def _phase(self, ax, ntwk, freq_ghz) -> None:
        s = np.asarray(ntwk.s)
        n = s.shape[1]
        for i in range(n):
            for j in range(n):
                if not self._want(i, j):
                    continue
                self._data(ax, freq_ghz, np.angle(s[:, i, j], deg=True), label=f"S{i + 1}{j + 1}")
        self._style_or_empty(ax, "Frequency (GHz)", "Phase (degrees)")

    def _differential_spectrum(self, ax, ntwk, freq_ghz, resolved, degrees: bool) -> None:
        _pair, positive, negative = resolved
        sdd, scc = differential_s(ntwk.s, positive, negative)
        if degrees:
            if self._want_diff("Sdd"):
                self._data(ax, freq_ghz, np.angle(sdd, deg=True), label="Sdd")
            if self._want_diff("Scc"):
                self._data(ax, freq_ghz, np.angle(scc, deg=True), label="Scc")
            self._style_or_empty(ax, "Frequency (GHz)", "Phase (degrees)")
        else:
            if self._want_diff("Sdd"):
                self._data(ax, freq_ghz, 20 * np.log10(np.maximum(np.abs(sdd), 1e-15)), label="|Sdd|")
            if self._want_diff("Scc"):
                self._data(ax, freq_ghz, 20 * np.log10(np.maximum(np.abs(scc), 1e-15)), label="|Scc|")
            self._style_or_empty(ax, "Frequency (GHz)", "Magnitude (dB)")
