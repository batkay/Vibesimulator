"""Geometric connectivity of copper, independent of KiCad net names.

Traces use centerline segments (pours are omitted). Pieces join when their
polygons are within ``JOIN_MM``. Vias and pads participate so a netless
footprint coil can share one component with a named pad when the metal touches.
"""

from __future__ import annotations

import math

from shapely.geometry import Point

from ..board import Board
from ..board.geom import as_polygon

JOIN_MM = 0.25
_NODE_MM = 0.05

_geo_cache: dict[tuple, dict | None] = {}
_board_cache: dict[tuple, tuple[list, list[frozenset[int]]] | None] = {}


def _board_key(board: Board) -> tuple:
    return (id(board.copper), id(board.pads), id(board.vias))


def clear_copper_connect_cache() -> None:
    _geo_cache.clear()
    _board_cache.clear()


def geo_graph(board: Board, layer: str, origin: tuple[float, float]) -> dict | None:
    """Centerline path graph for the connected metal under ``origin`` on ``layer``."""
    qx = round(float(origin[0]) / 0.1)
    qy = round(float(origin[1]) / 0.1)
    key = (_board_key(board), layer, qx, qy)
    if key not in _geo_cache:
        _geo_cache[key] = _graph_at(board, layer, origin)
    return _geo_cache[key]


def _graph_at(board: Board, layer: str, origin: tuple[float, float]) -> dict | None:
    packed = _pieces_and_components(board)
    if packed is None:
        return None
    pieces, components = packed
    seed = _piece_at(pieces, layer, origin)
    if seed is None:
        return None
    comp = next((c for c in components if seed in c), None)
    if not comp:
        return None
    return _graph_for(pieces, comp)


def _pieces_and_components(board: Board) -> tuple[list[dict], list[frozenset[int]]] | None:
    key = _board_key(board)
    if key not in _board_cache:
        _board_cache[key] = _build_pieces_and_components(board)
    return _board_cache[key]


def _build_pieces_and_components(board: Board) -> tuple[list[dict], list[frozenset[int]]] | None:
    pieces: list[dict] = []
    parent: list[int] = []

    for poly in board.copper:
        if poly.kind == "zone":
            continue
        geom = as_polygon(poly.points, poly.holes)
        if geom is None or geom.is_empty:
            continue
        line = _centerline(poly.points)
        if line is None:
            continue
        a, b = line
        if math.dist(a, b) < _NODE_MM:
            coords = (a,)
        else:
            coords = (a, b)
        index = len(pieces)
        pieces.append(
            {"layer": poly.layer, "kind": poly.kind, "net": poly.net, "geom": geom, "coords": coords}
        )
        parent.append(index)

    for pad in board.pads:
        geom = as_polygon(pad.points)
        layer = pad.layers[0] if pad.layers else ""
        center = (float(pad.center[0]), float(pad.center[1]))
        index = len(pieces)
        pieces.append(
            {
                "layer": layer,
                "kind": "pad",
                "net": pad.net,
                "geom": geom or Point(center),
                "coords": (center,),
            }
        )
        parent.append(index)

    for via in board.vias:
        drill = max(float(via.drill_mm), 0.0) / 2.0
        center = (float(via.x), float(via.y))
        geom = Point(center).buffer(drill) if drill > 0 else Point(center)
        index = len(pieces)
        pieces.append(
            {"layer": "", "kind": "via", "net": via.net, "geom": geom, "coords": (center,)}
        )
        parent.append(index)

    if not pieces:
        return None

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def unite(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for left in range(len(pieces)):
        geom_a = pieces[left]["geom"]
        for right in range(left + 1, len(pieces)):
            geom_b = pieces[right]["geom"]
            if _geoms_meet(geom_a, geom_b):
                unite(left, right)

    groups: dict[int, set[int]] = {}
    for index in range(len(pieces)):
        root = find(index)
        groups.setdefault(root, set()).add(index)
    components = [frozenset(group) for group in groups.values()]
    return pieces, components


def _graph_for(pieces: list[dict], comp: frozenset[int]) -> dict | None:
    nodes: list[tuple[float, float]] = []
    link: dict[int, dict[int, float]] = {}
    comp_pieces: list[tuple[list[int], object]] = []

    for index in sorted(comp):
        piece = pieces[index]
        indexes = [_add_node(nodes, link, xy) for xy in piece["coords"]]
        if len(indexes) == 2:
            _add_edge(link, indexes[0], indexes[1], math.dist(piece["coords"][0], piece["coords"][1]))
        comp_pieces.append((indexes, piece["geom"]))

    for left in range(len(comp_pieces)):
        nodes_a, geom_a = comp_pieces[left]
        for right in range(left + 1, len(comp_pieces)):
            nodes_b, geom_b = comp_pieces[right]
            if not _geoms_meet(geom_a, geom_b):
                continue
            pair = _closest_nodes(nodes, nodes_a, nodes_b)
            if pair is None:
                continue
            i, j, gap = pair
            _add_edge(link, i, j, gap)

    if not nodes:
        return None
    return {"nodes": nodes, "adj": link}


def _add_node(nodes: list[tuple[float, float]], link: dict, xy: tuple[float, float]) -> int:
    for index, point in enumerate(nodes):
        if math.dist(point, xy) <= _NODE_MM:
            return index
    nodes.append((float(xy[0]), float(xy[1])))
    link[len(nodes) - 1] = {}
    return len(nodes) - 1


def _add_edge(link: dict[int, dict[int, float]], i: int, j: int, length: float) -> None:
    if i == j:
        return
    length = max(float(length), 0.0)
    link.setdefault(i, {})
    link.setdefault(j, {})
    for src, dst in ((i, j), (j, i)):
        have = link[src].get(dst)
        if have is None or length < have:
            link[src][dst] = length


def _piece_at(pieces: list[dict], layer: str, origin: tuple[float, float]) -> int | None:
    point = Point(origin)
    feature = None
    for index, piece in enumerate(pieces):
        geom = piece["geom"]
        if geom is None or geom.is_empty:
            continue
        if piece["kind"] == "via":
            if geom.distance(point) > 0.5:
                continue
        elif piece["layer"] != layer or not geom.covers(point):
            continue
        feature = index
    return feature


def _geoms_meet(geom_a, geom_b) -> bool:
    if geom_a is None or geom_b is None:
        return False
    try:
        return geom_a.distance(geom_b) <= JOIN_MM
    except Exception:
        return False


def _closest_nodes(nodes, group_a, group_b) -> tuple[int, int, float] | None:
    best = None
    for i in group_a:
        for j in group_b:
            if i == j:
                return i, j, 0.0
            gap = math.dist(nodes[i], nodes[j])
            if best is None or gap < best[2]:
                best = (i, j, gap)
    return best


def _centerline(points: list[tuple[float, float]]) -> tuple[tuple[float, float], tuple[float, float]] | None:
    cleaned = [(float(x), float(y)) for x, y in points]
    if len(cleaned) >= 2 and math.dist(cleaned[0], cleaned[-1]) < 1e-9:
        cleaned = cleaned[:-1]
    if not cleaned:
        return None
    count = len(cleaned)
    mx = sum(x for x, _y in cleaned) / count
    my = sum(y for _x, y in cleaned) / count
    centered = [(x - mx, y - my) for x, y in cleaned]
    sxx = sum(x * x for x, _y in centered)
    syy = sum(y * y for _x, y in centered)
    sxy = sum(x * y for x, y in centered)
    theta = 0.5 * math.atan2(2.0 * sxy, sxx - syy)
    ux, uy = math.cos(theta), math.sin(theta)
    projs = [x * ux + y * uy for x, y in centered]
    perps = [-x * uy + y * ux for x, y in centered]
    span = max(projs) - min(projs)
    width = max(perps) - min(perps)
    if span < max(0.05, width * 1.5):
        return ((mx, my), (mx, my))
    p0, p1 = min(projs), max(projs)
    return (mx + ux * p0, my + uy * p0), (mx + ux * p1, my + uy * p1)


def layer_at_z(board: Board, z: float) -> str | None:
    best = None
    for name in board.copper_names_top_to_bottom():
        lz = board.layer_z(name)
        if lz is None:
            continue
        dist = abs(lz - z)
        if best is None or dist < best[0]:
            best = (dist, name)
    return None if best is None else best[1]