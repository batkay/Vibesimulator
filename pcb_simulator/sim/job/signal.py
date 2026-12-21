"""The S-parameter job: crop, mesh, snap and trim the ports, write the payload."""

from __future__ import annotations

from ...board import Board
from ...model.crop import CropSettings, crop_board, region_ring
from ...model.mesh import Mesh, MeshSettings, PortBox, build_mesh
from ...model.ports import port_inside_region
from ..stop import ENERGY_FLOOR
from .copper import tag_copper
from .payload import job_dict, reject_collapsed, report_cells
from .port_trim import layer_copper, trim_to_gap


def prepare(
    board: Board,
    crop: CropSettings,
    ports: list[PortBox],
    mesh_settings: MeshSettings,
    n_freq: int = 401,
    end_criteria: float = ENERGY_FLOOR,
    nr_ts: int = 1_000_000,
    threads: int | None = None,
    progress=None,
    stop: str = "converged",
    conductivity: float = 5.8e7,
) -> tuple[dict, Mesh, list[str]]:
    warnings: list[str] = []
    cropped = crop_board(board, crop, progress=progress)
    warnings.extend(cropped.warnings)
    if cropped.region.is_empty or not region_ring(cropped.region):
        raise ValueError("The simulation region is empty.")
    usable = []
    for port in ports:
        if not port_inside_region(port, cropped.region):
            warnings.append(f"{port.name} is outside the simulation region and was left out.")
            continue
        usable.append(port)
    if not usable:
        raise ValueError("Add at least one port inside the simulation region.")
    if not cropped.copper:
        raise ValueError("The simulation region has no copper.")
    if progress is not None:
        progress({"event": "mesh"})
    mesh = build_mesh(board, cropped, usable, mesh_settings)
    report_cells(progress, mesh)
    snapped = []
    landings = []
    for port in usable:
        trimmed, strips = trim_to_gap(
            port.snapped(mesh.x, mesh.y, mesh.z), mesh, layer_copper(board, cropped, port)
        )
        reject_collapsed(trimmed)
        snapped.append(trimmed)
        landings.extend({"z": trimmed.start[2], "priority": 3, "polygon": s} for s in strips)
    job = job_dict(
        board, cropped, snapped, mesh, mesh_settings,
        n_freq=n_freq, end_criteria=end_criteria, nr_ts=nr_ts, threads=threads,
        progress=progress, stop=stop,
    )
    job["metals"].extend(landings)
    tag_copper(board, job, conductivity)
    warnings.extend(mesh.warnings)
    return job, mesh, warnings
