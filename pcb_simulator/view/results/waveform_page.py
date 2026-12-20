"""v(t) tab: the port voltages for one excitation."""

from __future__ import annotations

import numpy as np


class WaveformPageMixin:
    """Draws the saved port voltages against time."""

    def _voltage(self, ax, index: int) -> None:
        if not self._excitations:
            self._engine(False)
            ax.text(0.5, 0.5, "No time-domain samples in this result.", ha="center", va="center")
            ax.set_axis_off()
            return
        index = min(index, len(self._excitations) - 1)
        sample = self._excitations[index]
        time_ns = np.asarray(sample["t"], dtype=float) * 1e9
        voltage = np.asarray(sample["v"], dtype=float)
        if voltage.ndim == 1:
            self._data(ax, time_ns, voltage, label=self._names[index] if index < len(self._names) else "v")
        else:
            for row in range(voltage.shape[0]):
                name = self._names[row] if row < len(self._names) else f"P{row + 1}"
                self._data(ax, time_ns[: voltage.shape[1]], voltage[row], label=name)
        ax.set_xlabel("Time (ns)")
        ax.set_ylabel("Voltage (V)")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
        source = self._names[index] if index < len(self._names) else str(index + 1)
        ax.set_title(f"Excitation at {source}")
