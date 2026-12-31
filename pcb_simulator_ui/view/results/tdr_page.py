"""TDR tab: impedance against time with a distance axis on top."""

from __future__ import annotations

import numpy as np

from pcb_simulator.calc.differential import mixed_mode_networks
from pcb_simulator.calc.tdr import distance_m, tdr_impedance, tdr_ohm_limits, tdr_view_window


class TdrPageMixin:
    """Draws the single-ended TDR, or Zdiff and Zcommon for a pair."""

    def _tdr(self, ax, ntwk, index: int) -> None:
        time_s, impedance = tdr_impedance(ntwk, index)
        time_ns = np.asarray(time_s) * 1e9
        self._data(ax, time_ns, impedance, color="#0b6e4f")
        t0, t1 = tdr_view_window(time_s, impedance)
        ax.set_xlim(t0 * 1e9, t1 * 1e9)
        visible = (np.asarray(time_s) >= t0) & (np.asarray(time_s) <= t1)
        shown = impedance[visible] if np.any(visible) else impedance
        ax.set_ylim(*tdr_ohm_limits(shown))
        ax.set_xlabel("Time (ns)")
        ax.set_ylabel("Impedance (Ω)")
        ax.grid(True, alpha=0.3)
        eps = float(self.eps.value())

        def to_mm(t_ns):
            return distance_m(np.asarray(t_ns, dtype=float) * 1e-9, eps) * 1e3

        def to_ns(dist_mm):
            velocity = 299_792_458.0 / np.sqrt(eps)
            return np.asarray(dist_mm, dtype=float) * 1e-3 * 2 / velocity * 1e9

        top = ax.secondary_xaxis("top", functions=(to_mm, to_ns))
        top.set_xlabel("Distance (mm), constant-velocity estimate")
        ax.set_title(self._names[index] if index < len(self._names) else "")

    def _tdr_differential(self, ax, resolved) -> None:
        pair, positive, negative = resolved
        ntwk = self.displayed_tdr_network()
        diff, common = mixed_mode_networks(ntwk, positive, negative)
        time_s, z_diff = tdr_impedance(diff, 0)
        _t_common, z_common = tdr_impedance(common, 0)
        time_ns = np.asarray(time_s) * 1e9
        if self._want_diff("Sdd"):
            self._data(ax, time_ns, z_diff, color="#0b6e4f", label="Zdiff")
        if self._want_diff("Scc"):
            self._data(ax, time_ns, z_common, color="#1d4e89", label="Zcommon")
        if not ax.get_lines():
            self._engine(False)
            ax.text(0.5, 0.5, "Check a curve to show it.", ha="center", va="center")
            ax.set_axis_off()
            return
        t0, t1 = tdr_view_window(time_s, z_diff)
        ax.set_xlim(t0 * 1e9, t1 * 1e9)
        visible = (np.asarray(time_s) >= t0) & (np.asarray(time_s) <= t1)
        parts = []
        if self._want_diff("Sdd"):
            parts.append(z_diff[visible] if np.any(visible) else z_diff)
        if self._want_diff("Scc"):
            parts.append(z_common[visible] if np.any(visible) else z_common)
        shown = np.concatenate(parts) if parts else z_diff
        ax.set_ylim(*tdr_ohm_limits(shown))
        ax.set_xlabel("Time (ns)")
        ax.set_ylabel("Impedance (Ω)")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
        eps = float(self.eps.value())

        def to_mm(t_ns):
            return distance_m(np.asarray(t_ns, dtype=float) * 1e-9, eps) * 1e3

        def to_ns(dist_mm):
            velocity = 299_792_458.0 / np.sqrt(eps)
            return np.asarray(dist_mm, dtype=float) * 1e-3 * 2 / velocity * 1e9

        top = ax.secondary_xaxis("top", functions=(to_mm, to_ns))
        top.set_xlabel("Distance (mm), constant-velocity estimate")
        ax.set_title(f"{pair.name}  {pair.positive}/{pair.negative}")
