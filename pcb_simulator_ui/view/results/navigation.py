"""Drag-to-zoom, Home, and refitting the axes to the samples in view."""

from __future__ import annotations

from weakref import WeakKeyDictionary

import numpy as np
from matplotlib.ticker import AutoLocator, LogLocator, MaxNLocator, NullLocator


class NavigationMixin:
    """Mouse press and release on the chart, the zoom rectangle, and the toolbar view stack."""

    def _on_press(self, event) -> None:
        self._press = None
        if getattr(event, "button", None) != 1 or event.x is None or event.y is None or event.inaxes is None:
            return
        if not event.inaxes.get_navigate():
            return
        self._press = (float(event.x), float(event.y), event.inaxes, str(self.toolbar.mode))

    def _on_release(self, event) -> None:
        press = self._press
        self._press = None
        if press is None or event.x is None or event.y is None:
            return
        x0, y0, ax, mode = press
        moved = abs(event.x - x0) >= 5 or abs(event.y - y0) >= 5
        if mode:
            if not moved and getattr(event, "button", None) == 1:
                self._toggle_pin(event)
            return
        self.toolbar.remove_rubberband()
        if getattr(event, "button", None) != 1:
            return
        if not moved:
            self._toggle_pin(event)
            return
        self._zoom_to_rect(ax, x0, y0, float(event.x), float(event.y))

    def _drag_zoom_band(self, event) -> None:
        if self._press is None or event.x is None or event.y is None:
            return
        x0, y0, _ax, _mode = self._press
        if abs(event.x - x0) < 5 and abs(event.y - y0) < 5:
            return
        self.toolbar.draw_rubberband(event, x0, y0, float(event.x), float(event.y))

    def _zoom_to_rect(self, ax, x0: float, y0: float, x1: float, y1: float) -> None:
        """Zoom to a dragged rectangle and record it so Home can restore the view."""
        stack = self.toolbar._nav_stack
        if len(stack) == 0:
            self.toolbar.push_current()
        axes = []
        for item in (ax, *ax._twinned_axes.get_siblings(ax)):
            if item not in axes:
                axes.append(item)
        bbox = (x0, y0, x1, y1)
        try:
            for index, item in enumerate(axes):
                twinx = any(item.get_shared_x_axes().joined(item, prev) for prev in axes[:index])
                twiny = any(item.get_shared_y_axes().joined(item, prev) for prev in axes[:index])
                item._set_view_from_bbox(bbox, "in", None, twinx, twiny)
        except (ValueError, OverflowError):
            return
        for item in axes:
            self._rescale_visible(item)
        self.toolbar.push_current()
        self.canvas.draw_idle()

    def _hook_toolbar_zoom(self) -> None:
        """The magnifying-glass zoom uses the same rescale as a drag on the chart."""
        toolbar = self.toolbar
        original = toolbar.release_zoom

        def release_zoom(event, _original=original):
            before = {ax: (ax.get_xlim(), ax.get_ylim()) for ax in self.figure.axes}
            _original(event)
            zoomed = False
            for ax, (xlim, ylim) in before.items():
                if ax.get_xlim() != xlim or ax.get_ylim() != ylim:
                    zoomed = True
                    self._rescale_visible(ax)
            if zoomed:
                self._replace_current_view()
                self.canvas.draw_idle()

        toolbar.release_zoom = release_zoom

    def _rescale_visible(self, ax) -> bool:
        """Fit both axes to the samples inside the current window and refresh the ticks."""
        lines = [line for line in ax.get_lines() if line.get_gid() == "data"]
        if not lines:
            return False
        x0, x1 = sorted(float(value) for value in ax.get_xlim())
        y0, y1 = sorted(float(value) for value in ax.get_ylim())
        picked_x = []
        picked_y = []
        x_log = ax.get_xscale() == "log"
        y_log = ax.get_yscale() == "log"
        for line in lines:
            xs = np.asarray(line.get_xdata(), dtype=float).reshape(-1)
            ys = np.asarray(line.get_ydata(), dtype=float).reshape(-1)
            count = min(xs.size, ys.size)
            if count == 0:
                continue
            xs = xs[:count]
            ys = ys[:count]
            inside = (xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1) & np.isfinite(xs) & np.isfinite(ys)
            if x_log:
                inside &= xs > 0
            if y_log:
                inside &= ys > 0
            if not np.any(inside):
                continue
            picked_x.append(xs[inside])
            picked_y.append(ys[inside])
        self._retick(ax)
        if not picked_x:
            return False
        x_lo, x_hi = _padded_bounds(float(np.min(np.concatenate(picked_x))), float(np.max(np.concatenate(picked_x))), ax.get_xscale())
        y_lo, y_hi = _padded_bounds(float(np.min(np.concatenate(picked_y))), float(np.max(np.concatenate(picked_y))), ax.get_yscale())
        if ax.get_aspect() == "equal" and not x_log and not y_log:
            x_lo, x_hi, y_lo, y_hi = _square_bounds(x_lo, x_hi, y_lo, y_hi)
        ax.set_xlim(x_lo, x_hi)
        ax.set_ylim(y_lo, y_hi)
        return True

    def _retick(self, ax) -> None:
        _retick_axis(ax.xaxis, ax.get_xscale())
        _retick_axis(ax.yaxis, ax.get_yscale())

    def _replace_current_view(self) -> None:
        toolbar = self.toolbar
        stack = toolbar._nav_stack
        view = WeakKeyDictionary(
            {ax: (ax._get_view(), (ax.get_position(True).frozen(), ax.get_position().frozen()))
             for ax in self.figure.axes})
        if len(stack) == 0:
            stack.push(view)
        else:
            stack._elements[stack._pos] = view
        toolbar.set_history_buttons()

    def _reset_navigation(self) -> None:
        self._pins = {}
        self._press = None
        stack = getattr(getattr(self, "toolbar", None), "_nav_stack", None)
        if stack is not None:
            stack.clear()

    def _remember_view(self) -> None:
        stack = getattr(getattr(self, "toolbar", None), "_nav_stack", None)
        if stack is not None and len(stack) == 0:
            self.toolbar.push_current()


def _padded_bounds(lo: float, hi: float, scale: str) -> tuple[float, float]:
    if scale == "log":
        lo = max(lo, np.finfo(float).tiny)
        hi = max(hi, lo)
        log_lo = float(np.log10(lo))
        log_hi = float(np.log10(hi))
        span = log_hi - log_lo
        pad = 0.08 * span if span > 0 else 0.05
        return 10 ** (log_lo - pad), 10 ** (log_hi + pad)
    span = hi - lo
    pad = 0.08 * span if span > 0 else max(abs(lo), abs(hi), 1.0) * 0.05
    return lo - pad, hi + pad


def _square_bounds(x_lo: float, x_hi: float, y_lo: float, y_hi: float):
    x_span = x_hi - x_lo
    y_span = y_hi - y_lo
    if x_span <= 0 or y_span <= 0 or abs(x_span - y_span) <= 1e-15 * max(x_span, y_span, 1.0):
        return x_lo, x_hi, y_lo, y_hi
    if x_span < y_span:
        mid = (x_lo + x_hi) / 2
        half = y_span / 2
        return mid - half, mid + half, y_lo, y_hi
    mid = (y_lo + y_hi) / 2
    half = x_span / 2
    return x_lo, x_hi, mid - half, mid + half


def _retick_axis(axis, scale: str) -> None:
    locator = axis.get_major_locator()
    if isinstance(locator, NullLocator):
        return
    if scale == "log":
        axis.set_major_locator(LogLocator())
    elif isinstance(locator, (AutoLocator, MaxNLocator, LogLocator)):
        axis.set_major_locator(AutoLocator())
