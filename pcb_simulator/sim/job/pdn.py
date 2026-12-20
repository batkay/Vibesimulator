"""The PDN field job: power and reference nets, load ports, VRM, and parts.

The DC sheet solve is ``pcb_simulator/pdn``. This is only the openEMS run.
"""

from __future__ import annotations

from ...board import Board
from ...model.crop import CropSettings, crop_board, region_ring
from ...model.mesh import Mesh, MeshSettings, build_mesh
from .copper import tag_copper
from .payload import job_dict, reject_collapsed, report_cells
from .pdn_parts import pdn_excitation


def pdn_mesh_settings(f_max_hz: float, signal: bool) -> MeshSettings:
    """Plane mesh, or the S-parameter mesh when ``signal`` is set.

    The plane pitch is 1 mm with two cells through each dielectric. The signal
    mesh is the app default: 0.2 mm copper, four dielectric cells, 0.05 mm floor.
    """
    if signal:
        return MeshSettings(f_max_hz=f_max_hz, mesh_f_hz=f_max_hz)
    return MeshSettings(
        f_max_hz=f_max_hz,
        mesh_f_hz=f_max_hz,
        cells_per_feature=2,
        min_cell_mm=0.2,
        copper_cell_mm=1.0,
        z_cells_per_dielectric=2,
    )


def prepare_pdn(
    board: Board,
    crop: CropSettings,
    power_net: str,
    reference_net: str,
    vrm,
    loads: list,
    parts: list,
    mesh_settings: MeshSettings,
    conductivity: float,
    n_freq: int = 201,
    end_criteria: float = 1e-4,
    nr_ts: int = 1_000_000,
    threads: int | None = None,
    progress=None,
) -> tuple[dict, Mesh, list[str]]:
    """Field job for the power and reference nets. The sheet solve is separate."""
    warnings: list[str] = []
    if vrm is None:
        raise ValueError("Place a VRM on the power net.")
    if not loads:
        raise ValueError("Place at least one load.")
    narrowed = CropSettings(
        mode=crop.mode,
        rect=crop.rect,
        margin_mm=crop.margin_mm,
        selected_nets=[power_net] if power_net else [],
        reference_net=reference_net,
    )
    cropped = crop_board(board, narrowed, progress=progress)
    warnings.extend(cropped.warnings)
    if cropped.region.is_empty or not region_ring(cropped.region):
        raise ValueError("The simulation region is empty.")
    ports, extras, stamps, notes = pdn_excitation(board, power_net, reference_net, vrm, loads, parts)
    warnings.extend(notes)
    load_names = {load.name for load in loads}
    if not any(port.name in load_names for port in ports):
        raise ValueError("Add at least one load whose clicks land on copper.")
    if cropped.vias:
        warnings.append(
            "Vias are solid cylinders of the drill radius. A plated barrel has less copper than that."
        )
    if progress is not None:
        progress({"event": "mesh"})
    seeded = list(ports) + [item["box"] for item in extras]
    mesh = build_mesh(board, cropped, seeded, mesh_settings)
    report_cells(progress, mesh)
    snapped = [port.snapped(mesh.x, mesh.y, mesh.z) for port in ports]
    for port in snapped:
        reject_collapsed(port)
    job = job_dict(
        board, cropped, snapped, mesh, mesh_settings,
        n_freq=n_freq, end_criteria=end_criteria, nr_ts=nr_ts, threads=threads,
        progress=progress, stop="energy",
    )
    tag_copper(board, job, conductivity)
    elements = []
    shorts = []
    for item in extras:
        box = item["box"].snapped(mesh.x, mesh.y, mesh.z)
        reject_collapsed(box)
        record = {
            "name": box.name,
            "ny": box.exc_dir,
            "start": list(box.start),
            "stop": list(box.stop),
        }
        if item["kind"] == "short":
            shorts.append(record)
        else:
            record.update(item["values"])
            elements.append(record)
    job["elements"] = elements
    job["shorts"] = shorts
    stamped = {stamp["name"] for stamp in stamps}
    job["load_ports"] = [port.name for port in ports if port.name not in stamped]
    job["stamps"] = stamps
    warnings.extend(mesh.warnings)
    return job, mesh, warnings
