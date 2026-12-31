"""Hover tooltip, the TDR probe sent to the board, and points clicked onto the chart."""

from __future__ import annotations

import numpy as np
from matplotlib.lines import Line2D
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QToolTip

from pcb_simulator.calc.tdr import distance_m


_HOVER_PX = 16


class HoverMixin:
    """Nearest-sample lookup shared by the hover tooltip and the pinned points."""

    def _drop_hover(self) -> None:
        self._hover_text = ""
        self._hover_key = None
        self._hover_marker = None
        QToolTip.hideText()
        self._sync_probe(None)

    def _sync_probe(self, time_ns: float | None) -> None:
        token = None
        if time_ns is not None and self._tab_title() == "TDR":
            token = round(float(time_ns), 6)
        if token == self._probe_token:
            return
        self._probe_token = token
        if token is None:
            self.tdr_probe.emit(None)
            return
        choice, index = self._current_choice()
        self.tdr_probe.emit({"time_s": float(time_ns) * 1e-9, "choice": choice, "index": index})

    def _leave_hover(self, *_args) -> None:
        if self._press is not None and self._press[3] == "":
            self.toolbar.remove_rubberband()
        self._press = None
        marker = self._hover_marker
        had = bool(self._hover_text) or marker is not None
        self._hover_text = ""
        self._hover_key = None
        self._hover_marker = None
        if marker is not None:
            try:
                marker.remove()
            except ValueError:
                pass
        if had:
            QToolTip.hideText()
            if marker is not None:
                self.canvas.draw_idle()
        self._sync_probe(None)

    def _on_hover(self, event) -> None:
        if getattr(self.toolbar, "_zoom_info", None) is not None or getattr(self.toolbar, "_pan_info", None) is not None:
            return
        if self._press is not None and self._press[3] == "":
            self._drag_zoom_band(event)
            return
        hit = self._nearest_sample(event)
        if hit is None:
            self._leave_hover()
            return
        ax, line, index, x, y = hit
        self._sync_probe(x if self._tab_title() == "TDR" else None)
        self._hover_text = self._format_hover(ax, line, x, y)
        key = (id(line), index)
        if key != self._hover_key:
            self._hover_key = key
            self._move_hover_marker(ax, x, y, line.get_color())
            self.canvas.draw_idle()
        QToolTip.showText(QCursor.pos(), self._hover_text, self.canvas)

    def _nearest_sample(self, event):
        if event is None or event.x is None or event.y is None or event.inaxes is None:
            return None
        best = None
        best_d = float(_HOVER_PX * _HOVER_PX)
        for ax in self.figure.axes:
            for line in ax.get_lines():
                if line.get_gid() != "data":
                    continue
                xs = np.asarray(line.get_xdata(), dtype=float).reshape(-1)
                ys = np.asarray(line.get_ydata(), dtype=float).reshape(-1)
                count = min(xs.size, ys.size)
                if count == 0:
                    continue
                xs = xs[:count]
                ys = ys[:count]
                finite = np.isfinite(xs) & np.isfinite(ys)
                if not np.any(finite):
                    continue
                try:
                    displayed = line.get_transform().transform(np.column_stack((xs, ys)))
                except (ValueError, OverflowError):
                    continue
                distance = (displayed[:, 0] - event.x) ** 2 + (displayed[:, 1] - event.y) ** 2
                distance[~finite] = np.inf
                index = int(np.argmin(distance))
                if not np.isfinite(distance[index]) or distance[index] > best_d:
                    continue
                best_d = float(distance[index])
                best = (ax, line, index, float(xs[index]), float(ys[index]))
        return best

    def _format_hover(self, ax, line, x: float, y: float) -> str:
        label = line.get_label() or ""
        if label.startswith("_"):
            label = ""
        if not label:
            label = ax.get_title() or ""
        head = f"{label}\n" if label else ""
        if self._tab_title() == "TDR":
            eps = float(self.eps.value())
            mm = float(distance_m([x * 1e-9], eps)[0]) * 1e3
            where = "before the port" if x < 0 else f"{mm:.2f} mm along the trace"
            return f"{head}{x:.4g} ns   {y:.4g} Ω\n{where}"
        if self._tab_title() == "Smith":
            radius = float(np.hypot(x, y))
            angle = float(np.degrees(np.arctan2(y, x)))
            return f"{head}Re {x:.4g}   Im {y:.4g}\n|S| {radius:.4g}   ∠ {angle:.1f}°"
        xlabel = ax.get_xlabel() or "x"
        ylabel = ax.get_ylabel() or "y"
        return f"{head}{xlabel}  {x:.4g}\n{ylabel}  {y:.4g}"

    def _move_hover_marker(self, ax, x: float, y: float, color) -> None:
        marker = self._hover_marker
        if marker is not None:
            try:
                marker.remove()
            except ValueError:
                pass
        marker = Line2D(
            [x],
            [y],
            marker="o",
            markersize=7,
            linestyle="none",
            color=color,
            markeredgecolor="white",
            markeredgewidth=0.8,
            zorder=5,
        )
        marker.set_gid("hover")
        marker.set_label("_hover")
        ax.add_line(marker)
        self._hover_marker = marker

    def _toggle_pin(self, event) -> None:
        hit = self._nearest_sample(event)
        if hit is None:
            return
        ax, line, index, x, y = hit
        key = (id(line), index)
        if key in self._pins:
            self._remove_pin(key)
        else:
            self._add_pin(key, ax, line, x, y)
        self.canvas.draw_idle()

    def _add_pin(self, key, ax, line, x: float, y: float) -> None:
        color = line.get_color()
        marker = Line2D(
            [x],
            [y],
            marker="o",
            markersize=6,
            linestyle="none",
            color=color,
            markeredgecolor="white",
            markeredgewidth=0.8,
            zorder=6,
        )
        marker.set_gid("pin")
        marker.set_label("_pin")
        ax.add_line(marker)
        note = ax.annotate(
            self._format_hover(ax, line, x, y),
            xy=(x, y),
            xytext=(8, 8),
            textcoords="offset points",
            fontsize=8,
            color="#1c1c1c",
            arrowprops={"arrowstyle": "-", "color": color, "lw": 0.6},
            bbox={"boxstyle": "round,pad=0.25", "fc": "#fff8e7", "ec": color, "lw": 0.6},
            zorder=6,
            annotation_clip=True,
        )
        self._pins[key] = (marker, note)

    def _remove_pin(self, key) -> None:
        for artist in self._pins.pop(key, ()):
            try:
                artist.remove()
            except ValueError:
                pass

    def _clear_pins(self, *_args) -> None:
        pins = list(self._pins.values())
        self._pins = {}
        for artists in pins:
            for artist in artists:
                try:
                    artist.remove()
                except ValueError:
                    pass
        if pins:
            self.canvas.draw_idle()
