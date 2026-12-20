"""ODB++ and IPC-2581 are Y-up. The board view draws +Y down, as KiCad does."""

from __future__ import annotations

from ...board import Board


def flip_y(board: Board) -> Board:
    """Negate Y on a Y-up board. Call once, after geometry is built."""

    def fy(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
        return [(x, -y) for x, y in points]

    for poly in board.copper:
        poly.points = fy(poly.points)
        poly.holes = [fy(ring) for ring in poly.holes]
    for pad in board.pads:
        pad.points = fy(pad.points)
        pad.center = (pad.center[0], -pad.center[1])
    for via in board.vias:
        via.y = -via.y
    if board.outline:
        board.outline = fy(board.outline)
    board.holes = [fy(ring) for ring in board.holes]
    return board
