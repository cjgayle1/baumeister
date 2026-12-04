"""Cutting a build open: grid in, grid out.

These are the two ways D2 shows an interior. A dollhouse cutaway lops everything off above a
height; a vertical section takes one half away. Neither knows what a picture is, because step 4
hands them to the job writer and step 7 shares them with `query`.

Both take world coordinates and neither re-origins the result. World coordinates are what makes
clipping compose: a clipped grid has smaller bounds, so a build coordinate would mean a different
height on the second clip than it did on the first, and a section of a cutaway would be off by
whatever the cutaway removed. Keeping the coordinates a cell already had is also what lets a
projection of a clipped grid be drawn in the whole build's frame and overlay it cell for cell.

A clip that removes everything returns an empty grid rather than raising. `len(grid) == 0` and
`bounds() is None` already say so, and every caller that can meet an empty build has to handle
one anyway.
"""

from __future__ import annotations

from collections.abc import Callable

from baumeister.grid import Cell, Grid
from baumeister.views.space import Axis, Side


def clip_below(grid: Grid, y: int) -> Grid:
    """The dollhouse cutaway's grid (D2): every cell at or above world y removed.

    World coordinates are kept, so the result sits in the same frame the whole build does and a
    second clip means what it says.
    """
    return _kept(grid, lambda cell: cell.y < y)


def clip_half(grid: Grid, side: Side, coordinate: int) -> Grid:
    """The vertical section's grid (D2): the named course and everything beyond it removed.

    The side names both the axis and the direction, so south removes z at or above the coordinate
    and north removes z at or below it. The cut course itself always goes, which is what makes
    the two halves of one coordinate complementary.
    """
    axis = side.axis
    if side.toward_origin:
        return _kept(grid, lambda cell: _on(cell, axis) > coordinate)
    return _kept(grid, lambda cell: _on(cell, axis) < coordinate)


def _kept(grid: Grid, keep: Callable[[Cell], bool]) -> Grid:
    """A fresh grid holding the cells `keep` accepts, at the coordinates they already had.

    An ordinary grid with its own event log, not a view onto the original. The log of a clipped
    grid is not history of anything a blueprint did and nothing reads it; the schematic writer
    and everything in this package read the cells.
    """
    clipped = Grid()
    for cell, state in grid.blocks():
        if keep(cell):
            clipped.set_block(cell.x, cell.y, cell.z, state)
    return clipped


def _on(cell: Cell, axis: Axis) -> int:
    return {Axis.X: cell.x, Axis.Y: cell.y, Axis.Z: cell.z}[axis]
