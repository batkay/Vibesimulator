"""Geometry-based routes include netless footprint copper."""

import pytest

from pcb_simulator.board import Board, CopperPoly, StackLayer, assign_stackup_z
from pcb_simulator.model.mesh import PortBox
from pcb_simulator.model.trace_path import route_length, route_length_at, route_length_for_port, trace_point_at


def _segment(a, b, *, net="", source=""):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = (dx * dx + dy * dy) ** 0.5
    px, py = -dy / length * 0.3, dx / length * 0.3
    points = [(ax + px, ay + py), (bx + px, by + py), (bx - px, by - py), (ax - px, ay - py)]
    return CopperPoly(points, "F.Cu", net, "trace", feature_mm=0.6, source=source)


def test_netless_coil_segments_share_one_geo_route():
    board = Board(thickness_mm=1.6)
    board.outline = [(0, 0), (40, 0), (40, 10), (0, 10)]
    board.stackup = []
    board.layers = []
    board.copper = [
        _segment((0, 5), (15, 5), source="AE1:fp_line"),
        _segment((15, 5), (15, 8), source="AE1:fp_line"),
        _segment((15, 8), (25, 8), source="AE1:fp_line"),
    ]
    length = route_length_at(board, "F.Cu", (2.0, 5.0))
    assert length == pytest.approx(26.0, abs=1.0)


def test_geo_route_ignores_named_net_split_when_metal_touches():
    """Two net labels on one continuous strip still measure one length by geometry."""
    board = Board(thickness_mm=1.6)
    board.outline = [(0, 0), (30, 0), (30, 5), (0, 5)]
    board.copper = [
        _segment((0, 2.5), (12, 2.5), net="A"),
        _segment((12, 2.5), (24, 2.5), net="B"),
    ]
    by_net = route_length(board, "A", (1.0, 2.5))
    by_geo = route_length_at(board, "F.Cu", (1.0, 2.5))
    assert by_net == pytest.approx(11.0, abs=1.0)
    assert by_geo == pytest.approx(22.0, abs=1.5)


def test_one_net_inductor_path_follows_netless_metal_between_pads():
    """Both terminals on one net label; the spiral is netless footprint copper."""
    board = Board(thickness_mm=1.6)
    board.stackup = [
        StackLayer("F.Cu", "copper", 0.035),
        StackLayer("core", "dielectric", 1.53, eps_r=4.5),
        StackLayer("B.Cu", "copper", 0.035),
    ]
    assign_stackup_z(board.stackup)
    board.outline = [(0, 0), (50, 0), (50, 15), (0, 15)]
    pad_a = _segment((0, 5), (1, 5), net="ANT")
    pad_b = _segment((48, 5), (49, 5), net="ANT")
    board.copper = [
        pad_a,
        _segment((1, 5), (20, 5), source="AE1:fp_line"),
        _segment((20, 5), (20, 10), source="AE1:fp_line"),
        _segment((20, 10), (45, 10), source="AE1:fp_line"),
        _segment((45, 10), (45, 5), source="AE1:fp_line"),
        pad_b,
    ]
    port = PortBox(
        "P1",
        50.0,
        "z",
        start=(0.5, 5.0, 0.0),
        stop=(0.5, 5.0, 1.6),
        net="ANT",
    )
    assert route_length(board, "ANT", (0.5, 5.0)) == pytest.approx(1.0, abs=0.5)
    length = route_length_for_port(board, port)
    assert length is not None and length > 40.0
    point, clamped = trace_point_at(board, "F.Cu", (0.5, 5.0), 25.0)
    assert not clamped
    assert point[0] == pytest.approx(20.0, abs=1.5)