"""DC drop and AC sweep off the GUI thread. It does not start openEMS."""

from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from pcb_simulator.pdn.circuit import _fail, build_grid, solve_pdn


class _PdnThread(QThread):
    """DC drop and AC sweep off the GUI thread. It does not start openEMS."""

    finished_ok = Signal(object)

    def __init__(self, board, crop, power_net, reference, pitch, conductivity, plating, power_layer, ground_layer, vrm, loads, parts, ripple, step):
        super().__init__()
        self._job = (
            board,
            crop,
            power_net,
            reference,
            pitch,
            conductivity,
            plating,
            power_layer,
            ground_layer,
            vrm,
            loads,
            parts,
            ripple,
            step,
        )

    def run(self) -> None:
        board, crop, power_net, reference, pitch, conductivity, plating, power_layer, ground_layer, vrm, loads, parts, ripple, step = self._job
        try:
            grid = build_grid(board, crop, power_net, pitch, conductivity, plating, power_layer, ground_layer)
            result = solve_pdn(
                grid,
                power_net,
                reference,
                vrm,
                loads,
                parts,
                ripple_mv=ripple,
                step_a=step,
            )
        except Exception as exc:
            result = _fail(str(exc), [])
        self.finished_ok.emit(result)
