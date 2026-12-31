"""Smith tab, single-ended and differential."""

from __future__ import annotations

import numpy as np

from pcb_simulator.calc.differential import differential_s


class SmithPageMixin:
    """Draws S on a Smith chart and dots the last frequency."""

    def _smith(self, _index: int) -> None:
        import skrf.plotting as plotting

        # plotting.smith draws on the axes it is given and returns None.
        ax = self.figure.add_subplot(111)
        plotting.smith(ax=ax, draw_labels=True)
        ntwk = self.displayed_network()
        s = np.asarray(ntwk.s)
        handles = []
        for i in range(s.shape[1]):
            for j in range(s.shape[2]):
                if not self._want(i, j):
                    continue
                curve = s[:, i, j]
                line = self._data(ax, curve.real, curve.imag, label=f"S{i + 1}{j + 1}")
                self._mark_smith_end(ax, curve, line.get_color())
                handles.append(line)
        if handles:
            ax.legend(handles=handles, fontsize=8)

    def _smith_differential(self, resolved) -> None:
        import skrf.plotting as plotting

        pair, positive, negative = resolved
        ax = self.figure.add_subplot(111)
        plotting.smith(ax=ax, draw_labels=True)
        ntwk = self.displayed_network()
        sdd, scc = differential_s(ntwk.s, positive, negative)
        handles = []
        if self._want_diff("Sdd"):
            line = self._data(ax, np.real(sdd), np.imag(sdd), label=f"Sdd {pair.name}")
            self._mark_smith_end(ax, sdd, line.get_color())
            handles.append(line)
        if self._want_diff("Scc"):
            line = self._data(ax, np.real(scc), np.imag(scc), label=f"Scc {pair.name}")
            self._mark_smith_end(ax, scc, line.get_color())
            handles.append(line)
        if handles:
            ax.legend(handles=handles, fontsize=8)

    def _mark_smith_end(self, ax, curve, color: str) -> None:
        """Dot the last finite frequency so the end of the sweep is visible."""
        values = np.asarray(curve)
        finite = np.isfinite(values.real) & np.isfinite(values.imag)
        if not np.any(finite):
            return
        last = int(np.flatnonzero(finite)[-1])
        ax.plot(values.real[last], values.imag[last], marker="o", color=color, markersize=4, linestyle="none")
