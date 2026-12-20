"""The board's net table for formats that name nets inline."""

from __future__ import annotations

from ...board import Board


def remember_net(board: Board, name: str) -> None:
    if name and name not in board.nets.values():
        board.nets[len(board.nets)] = name
