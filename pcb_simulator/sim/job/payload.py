"""The JSON body both job kinds share: run settings, materials, copper, vias, ports, mesh."""

from __future__ import annotations

import time

from ...board import Board
from ...board.geom import solid_triangles
from ...model.crop import region_ring
from ...model.mesh import Mesh, MeshSettings, PortBox
from ...model.trace_path import route_length_for_port
from ..dielectric.djordjevic import dielectric_fields
from ..source import source_hz_for
from ..stop import JOB_STOPS


def report_cells(progress, mesh: Mesh) -> None:
    if progress is None:
        return
    progress(
        {
            "event": "cells",
            "count": mesh.cell_count,
            "cells": list(mesh.cells),
            "min_mm": mesh.dx_mm,
        }
    )


def reject_collapsed(port: PortBox) -> None:
    axis = {"x": 0, "y": 1, "z": 2}[port.exc_dir]
    if abs(port.start[axis] - port.stop[axis]) < 1e-9:
        raise ValueError(f"{port.name} collapsed onto one mesh line. Move it or refine the mesh.")


def job_dict(
    board: Board,
    cropped,
    ports: list[PortBox],
    mesh: Mesh,
    settings: MeshSettings,
    n_freq: int,
    end_criteria: float,
    nr_ts: int,
    threads: int | None,
    progress=None,
    stop: str = "converged",
) -> dict:
    payload = {
        "f_max_hz": settings.f_max_hz,
        "source_hz": source_hz_for(settings.f_max_hz, settings.mesh_f_hz),
        "n_freq": n_freq,
        "end_criteria": end_criteria,
        "nr_ts": nr_ts,
        "threads": threads,
        "pml": settings.pml_cells,
        "boundary": settings.boundary if settings.boundary in ("mur", "pml") else "pml",
        "stop": stop if stop in JOB_STOPS else "converged",
        "materials": _materials(board, cropped),
        "metals": _metals(board, cropped, progress),
        "vias": _vias(board, cropped),
        "ports": [
            {
                "name": port.name,
                "R": port.r_ohm,
                "exc_dir": port.exc_dir,
                "start": list(port.start),
                "stop": list(port.stop),
            }
            for port in ports
        ],
        "mesh": {"x": mesh.x, "y": mesh.y, "z": mesh.z},
        "port_names": [port.name for port in ports],
    }
    route_mm = _longest_route_mm(board, ports)
    if route_mm is not None:
        payload["route_mm"] = route_mm
    return payload


def _materials(board: Board, cropped) -> list[dict]:
    ring = region_ring(cropped.region)
    holes = [[(float(x), float(y)) for x, y in list(r.coords)[:-1]] for r in cropped.region.interiors]
    # One outline for every dielectric. The slabs share the crop, so the triangles are the same.
    outline = solid_triangles(ring, holes)
    materials = []
    for index, diel in enumerate(board.dielectrics()):
        # tanδ above 0 is the 10 GHz point of a Djordjevic–Sarkar Debye fit.
        # A constant conductivity matched at one frequency is far too lossy
        # at the bottom of the band, and the TDR then falls along a trace
        # whose width does not change. Blank or 0 stays a constant εr.
        materials.append(
            {
                "name": f"diel_{index + 1}",
                **dielectric_fields(diel.eps_r, diel.loss_tangent),
                "z0": diel.z_mm,
                "z1": (diel.z_mm or 0.0) + diel.thickness_mm,
                # Tessellated here so the solver process does not need shapely.
                "polygons": outline,
            }
        )
    return materials


def _metals(board: Board, cropped, progress) -> list[dict]:
    metals = []
    total = len(cropped.copper)
    last = time.monotonic()
    for index, poly in enumerate(cropped.copper):
        if progress is not None and (index == 0 or time.monotonic() - last >= 2.0):
            progress({"event": "triangles", "done": index, "total": total})
            last = time.monotonic()
        z = board.layer_z(poly.layer)
        if z is None:
            continue
        priority = {"zone": 1, "trace": 2, "pad": 3, "via": 4}.get(poly.kind, 2)
        for tri in solid_triangles(poly.points, poly.holes):
            if len(tri) >= 3:
                metals.append({"z": z, "priority": priority, "polygon": tri})
    return metals


def _vias(board: Board, cropped) -> list[dict]:
    vias = []
    for via in cropped.vias:
        z0, z1 = _via_z(board, via)
        if z0 is None or abs(z1 - z0) < 1e-9 or via.drill_mm <= 0:
            continue
        vias.append({"x": via.x, "y": via.y, "r": via.drill_mm / 2, "z0": min(z0, z1), "z1": max(z0, z1), "priority": 4})
    return vias


def _longest_route_mm(board: Board, ports: list[PortBox]) -> float | None:
    """Longest port route. The timestep cap has to cover every port."""
    lengths = [length for port in ports if (length := route_length_for_port(board, port)) is not None]
    return max(lengths) if lengths else None


def _via_z(board: Board, via) -> tuple[float | None, float | None]:
    names = board.copper_names_top_to_bottom()
    start, end = via.layers
    if start in names and end in names:
        i, j = names.index(start), names.index(end)
        spanned = names[min(i, j) : max(i, j) + 1]
    else:
        spanned = [start, end]
    zs = [board.layer_z(name) for name in spanned]
    zs = [z for z in zs if z is not None]
    if not zs:
        return None, None
    return min(zs), max(zs)
