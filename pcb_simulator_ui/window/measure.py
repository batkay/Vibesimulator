"""The measure tool and the TDR probe marker on the board."""

from __future__ import annotations

import math

from pcb_simulator.calc.tdr import distance_m
from pcb_simulator.model.trace_path import trace_point_for_port, trace_route


class MeasureMixin:
    """The measure tool and the TDR probe marker on the board."""

    def _on_measure(self, x0: float, y0: float, x1: float, y1: float) -> None:
        straight = math.dist((x0, y0), (x1, y1))
        route = None
        net = ""
        if self.board is not None:
            first = self.view.trace_net_at(x0, y0)
            second = self.view.trace_net_at(x1, y1)
            reference = self.project.reference_net
            if first and first == second and first != reference:
                net = first
                route = trace_route(self.board, net, (x0, y0), (x1, y1))
        self.port_list.blockSignals(True)
        self.port_list.setCurrentRow(-1)
        self.port_list.blockSignals(False)
        if route is not None:
            length, path = route
            self.view.add_measurement(path, f"{length:.2f} mm along {net}")
            self.statusBar().showMessage(f"{length:.2f} mm along {net}. {straight:.2f} mm straight.")
            return
        self.view.add_measurement([(x0, y0), (x1, y1)], f"{straight:.2f} mm")
        self.statusBar().showMessage(f"{straight:.2f} mm straight.")

    def _on_tdr_probe(self, spec) -> None:
        self._probe_spec = spec
        if not spec or self.board is None:
            self.view.set_probe([])
            return
        time_s = float(spec.get("time_s") or 0.0)
        if time_s <= 0:
            self.view.set_probe([])
            return
        eps = float(self.results.eps.value())
        distance = float(distance_m([time_s], eps)[0]) * 1e3
        marks = []
        for port in self._probe_ports(spec):
            found = trace_point_for_port(self.board, port, distance)
            if found is None:
                continue
            point, clamped = found
            caption = f"{distance:.1f} mm"
            if clamped:
                caption = "end of route"
            marks.append((point[0], point[1], caption))
        self.view.set_probe(marks)

    def _probe_ports(self, spec) -> list:
        choice = spec.get("choice")
        index = int(spec.get("index") or 0)
        if choice == "diff":
            if index < 0 or index >= len(self.project.pairs):
                return []
            pair = self.project.pairs[index]
            wanted = {pair.positive, pair.negative}
            return [port for port in self.project.ports if port.name in wanted]
        names = getattr(self.results, "_names", None) or []
        if 0 <= index < len(names):
            name = names[index]
            match = [port for port in self.project.ports if port.name == name]
            if match:
                return match
        if 0 <= index < len(self.project.ports):
            return [self.project.ports[index]]
        return []

    def _on_eps_eff(self, value: float) -> None:
        self.project.eps_eff = float(value)
        self._refresh_save_status()
        if self._probe_spec is not None:
            self._on_tdr_probe(self._probe_spec)
