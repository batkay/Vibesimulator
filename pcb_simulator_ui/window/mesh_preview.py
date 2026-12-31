"""Preview mesh on the GUI thread, and the cell-count gate."""

from __future__ import annotations

from pcb_simulator.model.crop import crop_board
from pcb_simulator.model.mesh import build_mesh, Mesh
from .solver_dialog import CONFIRM_CELLS_DEFAULT, WARN_CELLS_DEFAULT
from .solver_process import _settings


class MeshPreviewMixin:
    """Preview mesh on the GUI thread, and the cell-count gate."""

    def preview_mesh(self) -> Mesh | None:
        if self.board is None:
            return None
        try:
            cropped = crop_board(self.board, self._crop())
            mesh = build_mesh(self.board, cropped, list(self.project.ports), self._mesh_settings())
        except Exception as exc:
            self.preflight.setText(str(exc))
            return None
        self.mesh = mesh
        self.view.set_mesh(mesh)
        self._show_preflight(mesh, [])
        return mesh

    def _show_preflight(self, mesh: Mesh, warnings: list[str]) -> None:
        nx, ny, nz = mesh.cells
        mb = mesh.ram_bytes_rough() / 1e6
        text = f"{nx} × {ny} × {nz} = {mesh.cell_count:,} cells. Rough memory {mb:.0f} MB."
        if mesh.dx_max_mm > mesh.dx_mm * 1.05:
            text += f" Cells grade from {mesh.dx_mm:.3f} mm on copper to {mesh.dx_max_mm:.2f} mm in open space."
        elif mesh.dx_mm > 0:
            text += f" Cell size {mesh.dx_mm:.3f} mm."
        warn_at, _confirm_at = self._cell_limits()
        if mesh.cell_count > warn_at:
            text += " This is a large mesh."
        if warnings:
            text += " " + " ".join(warnings[:4])
        self.preflight.setText(text)

    def _cell_limits(self) -> tuple[int, int]:
        settings = _settings()
        return (
            int(settings.value("warn_cells", WARN_CELLS_DEFAULT)),
            int(settings.value("confirm_cells", CONFIRM_CELLS_DEFAULT)),
        )
