"""The ResultsView widget: tabs, banner, and dispatch to the page that draws."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QTabBar, QVBoxLayout, QWidget

from pcb_simulator.calc.network import network
from pcb_simulator.calc.passivity import active_band
from .chart import ChartMixin
from .curves import CurveListMixin
from .hover import HoverMixin
from .navigation import NavigationMixin
from .pdn_page import PdnPageMixin
from .s_page import SPageMixin
from .smith_page import SmithPageMixin
from .tdr_page import TdrPageMixin
from .waveform_page import WaveformPageMixin
from .z_page import ZPageMixin


DECAY_NOTICE = (
    "S did not converge before Max timesteps. The lines above name the band that was still moving. "
    "The late part of the TDR is unfinished, so the plot ends once the trace is past."
)


def _active_notice(f_lo: float, f_hi: float) -> str:
    band = f"{f_lo / 1e6:.4g} MHz" if f_hi - f_lo < 1.0 else f"{f_lo / 1e6:.4g}–{f_hi / 1e6:.4g} MHz"
    return (
        f"At {band} the result delivers power instead of absorbing it, which a board cannot do "
        "(for one port, Re Z11 is negative by more than 5% of |Z11|). The field had not settled "
        "at those frequencies, so those points are not a measurement."
    )


class ResultsView(
    ChartMixin,
    NavigationMixin,
    HoverMixin,
    CurveListMixin,
    SPageMixin,
    SmithPageMixin,
    ZPageMixin,
    TdrPageMixin,
    WaveformPageMixin,
    PdnPageMixin,
    QWidget,
):
    display_z0_changed = Signal(float)
    eps_eff_changed = Signal(float)
    export_csv_requested = Signal()
    export_pdn_requested = Signal()
    overlay_changed = Signal(str)
    tdr_probe = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._raw = None
        self._tdr_raw = None
        self._names: list[str] = []
        self._pairs: list = []
        self._excitations: list[dict] = []
        self._decayed = True
        self._show_s: set[tuple[int, int]] = set()
        self._show_diff: set[str] = {"Sdd", "Scc"}
        self._pdn = None
        self._show_pdn: set[str] = {"parts", "bare", "target"}
        self._pdn_load = ""
        self._si_banner = ""
        self._pdn_banner = ""
        self.decay_notice = ""
        self._popped = False
        self._hover_text = ""
        self._hover_key = None
        self._hover_marker = None
        self._probe_token = None
        self._press = None
        self._pins = {}
        self._build_chart()
        self.tabs = QTabBar()
        for title in ("Magnitude", "Phase", "Smith", "Z", "TDR", "v(t)", "PDN"):
            self.tabs.addTab(title)
        self.tabs.currentChanged.connect(self.redraw)
        self._build_si_controls()
        self.banner = QLabel("")
        self.banner.setWordWrap(True)
        self.banner.setStyleSheet("color: #8a5a00;")
        self._build_pdn_controls()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.banner)
        layout.addWidget(self.tabs)
        layout.addWidget(self._si_controls)
        layout.addWidget(self._pdn_controls)
        layout.addLayout(self._chart_bar)
        layout.addWidget(self.canvas, 1)
        layout.addWidget(self._chart_note, 1)
        self._pdn_controls.hide()
        self._say("Run a simulation to plot S, Z, and TDR.")

    def show_results(self, results: dict, eps_eff: float) -> None:
        self._raw = network(results["freq"], results["S"], results["z0"])
        tdr_s = results.get("S_tdr")
        self._tdr_raw = None if tdr_s is None else network(results["freq"], tdr_s, results["z0"])
        self._names = list(results["port_names"])
        self._excitations = list(results.get("excitations") or [])
        self._decayed = bool(results.get("decayed", True))
        count = self._raw.s.shape[1]
        self._show_s = {(i, i) for i in range(count)}
        self._show_diff = {"Sdd", "Scc"}
        self._rebuild_choices()
        self._fill_terms()
        self.eps.blockSignals(True)
        self.eps.setValue(float(eps_eff))
        self.eps.blockSignals(False)
        z0 = np.asarray(results["z0"], dtype=float).reshape(-1)
        if z0.size:
            self.z0.blockSignals(True)
            self.z0.setValue(float(np.real(z0[0])))
            self.z0.blockSignals(False)
        self._si_banner = ""
        notices = [] if self._decayed else [DECAY_NOTICE]
        band = active_band(results["freq"], results["S"], results["z0"])
        if band is not None:
            notices.append(_active_notice(*band))
        self.decay_notice = " ".join(notices)
        self.redraw()

    def set_pairs(self, pairs) -> None:
        """Pairs are DiffPair values. Adding one does not require a new solve."""
        self._pairs = list(pairs)
        self._rebuild_choices()
        self._fill_terms()
        if self._raw is not None:
            self.redraw()

    def clear(self) -> None:
        self._raw = None
        self._tdr_raw = None
        self._excitations = []
        self._show_s = set()
        self._pdn = None
        self._si_banner = ""
        self._pdn_banner = ""
        self.decay_notice = ""
        self.banner.setText("")
        self.terms.blockSignals(True)
        self.terms.clear()
        self.terms.blockSignals(False)
        self.pdn_table.setRowCount(0)
        self.pdn_terms.blockSignals(True)
        self.pdn_terms.clear()
        self.pdn_terms.blockSignals(False)
        self.pdn_terms.hide()
        self._say("Run a simulation to plot S, Z, and TDR.")

    def _tab_title(self) -> str:
        if self.tabs.count() == 0:
            return ""
        return self.tabs.tabText(self.tabs.currentIndex())

    def _apply_chrome(self, title: str) -> None:
        pdn = title == "PDN"
        self._si_controls.setVisible(not pdn)
        self._pdn_controls.setVisible(pdn)
        self.banner.setText(self._pdn_banner if pdn else self._si_banner)
        if self._popped:
            self._chart.setWindowTitle(title or "Chart")

    def _engine(self, labeled: bool) -> None:
        """Use constrained layout only when the canvas is tall enough for axis labels.

        A short figure makes constrained layout collapse the axes and warn.
        """
        use = labeled and self.canvas.height() >= 120
        self.figure.set_layout_engine("constrained" if use else "none")

    def redraw(self, *_args) -> None:
        # A TDR redraw drops the chart marker. Put the same sample back so the
        # board mark follows εeff instead of disappearing with the axes.
        hovering = self._probe_token
        self._drop_hover()
        self._reset_navigation()
        try:
            self._redraw_current()
        finally:
            self._remember_view()
            if hovering is not None and self._tab_title() == "TDR":
                self._sync_probe(hovering)

    def _redraw_current(self) -> None:
        title = self._tab_title()
        self._apply_chrome(title)
        if title == "PDN":
            self._draw_pdn()
            return
        ntwk = self.displayed_network()
        if ntwk is None:
            self._say("Run a simulation to plot S, Z, and TDR.")
            return
        kind, which = self._current_choice()
        pair = self._resolved_pair(which) if kind == "diff" else None
        if kind == "diff" and pair is None:
            self._say("This pair's ports are not in the loaded results.")
            return
        self._engine(True)
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        index = which
        freq_ghz = np.asarray(ntwk.f, dtype=float) / 1e9
        try:
            if title == "Magnitude":
                if pair is None:
                    self._magnitude(ax, ntwk, freq_ghz)
                else:
                    self._differential_spectrum(ax, ntwk, freq_ghz, pair, degrees=False)
            elif title == "Phase":
                if pair is None:
                    self._phase(ax, ntwk, freq_ghz)
                else:
                    self._differential_spectrum(ax, ntwk, freq_ghz, pair, degrees=True)
            elif title == "Smith":
                self.figure.clear()
                if pair is None:
                    self._smith(index)
                else:
                    self._smith_differential(pair)
            elif title == "Z":
                if pair is None:
                    self._impedance(ax, ntwk, freq_ghz, index)
                else:
                    self._differential_z(ax, freq_ghz, pair)
            elif title == "TDR":
                if pair is None:
                    self._tdr(ax, self.displayed_tdr_network(), index)
                else:
                    self._tdr_differential(ax, pair)
            else:
                if pair is None:
                    self._voltage(ax, index)
                else:
                    self._engine(False)
                    ax.text(
                        0.5,
                        0.5,
                        "This tab is the single-ended port waveforms.\nDifferential impedance is on the TDR and Z tabs.",
                        ha="center",
                        va="center",
                    )
                    ax.set_axis_off()
        except Exception as exc:
            self._engine(False)
            self.figure.clear()
            ax = self.figure.add_subplot(111)
            ax.text(0.5, 0.5, str(exc), ha="center", va="center", wrap=True)
            ax.set_axis_off()
        self.canvas.draw_idle()

    def _data(self, ax, *args, **kwargs):
        """Plot one curve and mark it so hover can find it. Grid lines stay unmarked."""
        line, = ax.plot(*args, **kwargs)
        line.set_gid("data")
        return line

    def _style_axes(self, ax, xlabel: str, ylabel: str) -> None:
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3)
        if ax.get_lines():
            ax.legend(fontsize=8)

    def _style_or_empty(self, ax, xlabel: str, ylabel: str) -> None:
        if not ax.get_lines():
            self._engine(False)
            ax.text(0.5, 0.5, "Check a curve to show it.", ha="center", va="center")
            ax.set_axis_off()
            return
        self._style_axes(ax, xlabel, ylabel)

    def _say(self, text: str) -> None:
        self._drop_hover()
        self._reset_navigation()
        self._engine(False)
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.text(0.5, 0.5, text, ha="center", va="center")
        ax.set_axis_off()
        self.canvas.draw_idle()
        self._remember_view()
