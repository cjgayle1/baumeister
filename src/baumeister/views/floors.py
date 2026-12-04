"""What is under a floor plan, and where that course is open.

A plan draws the course where the walls, the doors and the furniture are, which is one course
above the floor a person stands on. So the floor itself is in no plan, and a hole in it is in no
text the engine writes: it moves one count in a material histogram nobody has a reference for.
This module is the one answer to "where would I fall through", and both the drawing and
`query stats` read it, so the mark on a plan and the number on a level row cannot drift.

Open means three things at once, and the third is the one that makes the rule usable. A cell is
open when it is empty on the plan's own course, empty on the course below, and that lower cell
cannot be reached from the frame's edge through the empty cells of its own course,
four-connected. Without the third clause a build whose bounds are wider than its walls, which is
every build with a roof overhang or a porch, draws a border of marks around the outside of every
plan: the sky is empty and there is nothing under it either. Four-connected because a diagonal
leak is not one a person can walk through. The doctrine is `views/levels.py`'s: a geometric
signal read literally means something nobody asked about, so the clause that makes it mean what
a person means is written down here rather than assumed.

Nothing here asks where a storey is. A mezzanine the level heuristic misses is marked exactly
like a storey it finds, because the failure this module exists to fix is an instrument that could
not see something, and an instrument that only looks where a heuristic points can fail the same
way twice.

This is presentation and not lint (D5). The rule says which cells have nothing under them and
judges none of them: a stairwell is an opening and reads exactly like a hole, because both are
cells you would fall through. Telling the two apart is the reader's, and P3's.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from baumeister.grid import AIR, Bounds, Grid


@dataclass(frozen=True)
class Floor:
    """The course under a plan, and where that course is open."""

    y: int | None
    """The course below, in build space. None when the plan is the lowest course of the frame and
    there is nothing below it to check."""

    openings: frozenset[tuple[int, int]] = frozenset()
    """(column, row) of every cell the plan draws that has nothing under it. The same numbers
    `Projection.columns` and `Projection.rows` carry."""


def floor_openings(grid: Grid, y: int, *, frame: Bounds) -> frozenset[tuple[int, int]]:
    """Every cell of the plan at world `y` with nothing under it.

    A cell qualifies on three counts: it is empty at `y`, the cell at `y - 1` is empty, and that
    lower cell cannot be reached from the frame's edge through the empty cells of its own course,
    four-connected. The third is what keeps the sky outside a roof overhang and the ground beyond
    a porch from reading as holes in a floor. Empty when `y - 1` is below the frame.

    The scan is over the frame rather than over the grid's own bounds, so a projection of a
    clipped grid drawn in the whole build's frame marks the same cells as the projection of the
    whole build (D7).
    """
    below = y - 1
    if below < frame.min.y:
        return frozenset()
    width, _, length = frame.size
    empty = {
        (column, row)
        for row in range(length)
        for column in range(width)
        if _air(grid, frame, column, below, row)
    }
    outside = _reachable_from_the_edge(empty, width, length)
    return frozenset(cell for cell in empty - outside if _air(grid, frame, cell[0], y, cell[1]))


def _air(grid: Grid, frame: Bounds, column: int, y: int, row: int) -> bool:
    return grid.get_block(frame.min.x + column, y, frame.min.z + row).name == AIR.name


def _reachable_from_the_edge(
    empty: set[tuple[int, int]], width: int, length: int
) -> set[tuple[int, int]]:
    """Every empty cell connected to the outside, four-connected.

    Outside is outside: the sky around a roof, the ground beyond a porch and the air around a
    gable all start at the frame's edge, and none of them is a hole in a floor.
    """
    edge = [cell for cell in empty if cell[0] in (0, width - 1) or cell[1] in (0, length - 1)]
    seen = set(edge)
    queue = deque(edge)
    while queue:
        column, row = queue.popleft()
        for neighbour in (
            (column - 1, row),
            (column + 1, row),
            (column, row - 1),
            (column, row + 1),
        ):
            if neighbour in empty and neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    return seen
