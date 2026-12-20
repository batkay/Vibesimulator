"""Splitter panes: results on the left, board in the middle, layers on the right."""

from __future__ import annotations

from PySide6.QtCore import Qt


class PanesMixin:
    """Splitter panes: results on the left, board in the middle, layers on the right."""

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._apply_pane_sizes()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        dock = self._solver_dock
        if dock is not None and not self._log_sized:
            self._log_sized = True
            self.resizeDocks([dock], [88], Qt.Orientation.Vertical)

    def _on_splitter_moved(self, _pos: int, _index: int) -> None:
        if not self._applying_sizes:
            self._splitter_dragged = True

    def _apply_pane_sizes(self) -> None:
        """Results on the left, the board in the center, layers on the right when that pane is open."""
        splitter = self._splitter
        if splitter is None or splitter.count() != 3 or self._splitter_dragged or self._applying_sizes:
            return
        width = splitter.width()
        if width < 100:
            return
        layers = getattr(self, "_layers_panel", None)
        layers_open = self._layers_open
        results_open = self._results_open
        visible = int(results_open) + 1 + int(layers_open)
        handles = splitter.handleWidth() * max(visible - 1, 0)
        usable = max(width - handles, 1)
        side = min(220, max(160, usable // 5)) if layers_open else 0
        rest = max(usable - side, 1)
        if results_open:
            results_w = max(200, int(rest * 0.25))
            if results_w >= rest:
                results_w = max(rest // 4, 1)
            board = rest - results_w
        else:
            results_w = 0
            board = rest
        self._applying_sizes = True
        splitter.setSizes([results_w, board, side])
        self._applying_sizes = False

    def _toggle_results_panel(self, show: bool) -> None:
        """Run → Results shows or hides the plots on the left of the board."""
        panel = self.results
        splitter = self._splitter
        if splitter is None or splitter.count() != 3:
            return
        self._results_open = bool(show)
        sizes = list(splitter.sizes())
        if show:
            panel.setMinimumWidth(200)
            panel.show()
            if self._splitter_dragged:
                take = min(max(200, sizes[1] // 4), sizes[1])
                self._applying_sizes = True
                splitter.setSizes([take, sizes[1] - take, sizes[2]])
                self._applying_sizes = False
            else:
                self._apply_pane_sizes()
            splitter.setCollapsible(0, False)
        else:
            returned = sizes[0]
            splitter.setCollapsible(0, True)
            panel.setMinimumWidth(0)
            panel.hide()
            if self._splitter_dragged:
                self._applying_sizes = True
                splitter.setSizes([0, sizes[1] + returned, sizes[2]])
                self._applying_sizes = False
            else:
                self._apply_pane_sizes()
        button = getattr(self, "_results_button", None)
        if button is not None and button.isChecked() != show:
            button.blockSignals(True)
            button.setChecked(show)
            button.blockSignals(False)

    def _toggle_layers_panel(self, show: bool) -> None:
        """View → Layers shows or hides the layer list on the right of the board."""
        panel = getattr(self, "_layers_panel", None)
        splitter = self._splitter
        if panel is None or splitter is None or splitter.count() != 3:
            return
        self._layers_open = bool(show)
        sizes = list(splitter.sizes())
        if show:
            panel.setMinimumWidth(160)
            panel.show()
            if self._splitter_dragged:
                take = min(220, max(160, sizes[1] - 80))
                board = max(sizes[1] - take, 0)
                self._applying_sizes = True
                splitter.setSizes([sizes[0], board, sizes[1] - board])
                self._applying_sizes = False
            else:
                self._apply_pane_sizes()
            splitter.setCollapsible(2, False)
        else:
            returned = sizes[2]
            splitter.setCollapsible(2, True)
            panel.setMinimumWidth(0)
            panel.hide()
            if self._splitter_dragged:
                self._applying_sizes = True
                splitter.setSizes([sizes[0], sizes[1] + returned, 0])
                self._applying_sizes = False
            else:
                self._apply_pane_sizes()
        button = getattr(self, "_layers_button", None)
        if button is not None and button.isChecked() != show:
            button.blockSignals(True)
            button.setChecked(show)
            button.blockSignals(False)
