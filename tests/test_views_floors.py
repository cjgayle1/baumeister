"""Where a plan has nothing under it: the rule, one case per clause.

The enclosure clause is the one the launch note does not state and the one a future reader will
be tempted to simplify away, so it has two cases of its own: the ring outside a roof overhang,
which is what a build without the clause draws a border of marks around, and a cell that touches
the outside only on the diagonal, which is not a gap anybody can walk through. Prior art for the
shape is `tests/test_views_levels.py`, which proves `detect_levels`' added clause the same way.

The grids are synthetic and small enough to read in the assertion. The fixtures are the gate's
exam (`tests/test_gate_p2.py`), so nothing here opens either twin.
"""

from collections.abc import Sequence

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import (
    FLOOR_CHARACTER,
    FLOOR_LOWEST,
    Side,
    clip_below,
    elevation,
    plan,
)

FLOOR = BlockState("oak_planks")
WALL = BlockState("cobblestone")
ROOF = BlockState("stone")
LID = BlockState("oak_slab")

SIDE = 5
"""A 5 by 5 plate: wide enough to have an inside two cells away from every edge."""

PLATE_Y = 0
PLAN_Y = 1
ROOF_Y = 2


def storey(*, holes: Sequence[tuple[int, int]] = (), overhang: int = 0) -> Grid:
    """A plate at y 0, a wall ring on the course above it, and an optional wider roof at y 2.

    The overhang is the shape that makes the enclosure clause necessary: it widens the build's
    bounds past its walls, so the plan's frame has a ring of cells with open sky under them.
    """
    grid = Grid()
    empty = set(holes)
    for x in range(SIDE):
        for z in range(SIDE):
            if (x, z) not in empty:
                grid.set_block(x, PLATE_Y, z, FLOOR)
            if x in (0, SIDE - 1) or z in (0, SIDE - 1):
                grid.set_block(x, PLAN_Y, z, WALL)
    if overhang:
        for x in range(-overhang, SIDE + overhang):
            for z in range(-overhang, SIDE + overhang):
                grid.set_block(x, ROOF_Y, z, ROOF)
    return grid


def test_a_hole_in_a_plate_is_marked_where_it_is() -> None:
    drawn = plan(storey(holes=[(2, 2)]), PLAN_Y)

    assert drawn.floor is not None
    assert drawn.floor.openings == frozenset({(2, 2)})
    assert _marks(drawn.as_text()) == [(2, 2)]
    assert "  *  floor at y 00: 1 cell open" in drawn.as_text()


def test_a_whole_plate_says_so_rather_than_saying_nothing() -> None:
    """The distinction the line exists for: checked and whole, against never looked at."""
    drawn = plan(storey(), PLAN_Y)

    assert drawn.floor is not None
    assert drawn.floor.openings == frozenset()
    assert FLOOR_CHARACTER not in drawn.as_text().split("legend")[0]
    assert "  *  floor at y 00: none open" in drawn.as_text()


def test_a_two_cell_opening_is_marked_whole() -> None:
    drawn = plan(storey(holes=[(2, 2), (2, 3)]), PLAN_Y)

    assert _marks(drawn.as_text()) == [(2, 2), (2, 3)]
    assert "  *  floor at y 00: 2 cells open" in drawn.as_text()


def test_the_ring_outside_a_roof_overhang_is_not_a_hole_in_a_floor() -> None:
    """Without the enclosure clause this is a border of marks around every plan of every build
    whose bounds are wider than its walls, and the clean gate twin would read as faulty (D4)."""
    drawn = plan(storey(overhang=1), PLAN_Y)

    assert drawn.floor is not None
    assert drawn.floor.openings == frozenset()
    assert (len(drawn.columns), len(drawn.rows)) == (SIDE + 2, SIDE + 2)


def test_an_overhang_does_not_hide_a_hole_inside_it() -> None:
    drawn = plan(storey(holes=[(2, 2)], overhang=1), PLAN_Y)

    assert _marks(drawn.as_text()) == [(3, 3)]
    assert "1 cell open" in drawn.as_text()


def test_a_cell_that_leaks_only_on_the_diagonal_is_still_enclosed() -> None:
    """Four-connected, because a diagonal leak is not one a person can walk through. The corner
    cell is on the frame's edge and is outside; the one touching it corner to corner is not."""
    drawn = plan(storey(holes=[(0, 0), (1, 1)]), PLAN_Y)

    assert drawn.floor is not None
    assert drawn.floor.openings == frozenset({(1, 1)})


def test_a_block_standing_over_an_opening_keeps_its_letter() -> None:
    """DP3: an opening with something on it is not a cell you can fall through. The floor course
    itself, the elevations and the cutaways are where a block with nothing under it is seen."""
    grid = storey(holes=[(2, 2)])
    grid.set_block(2, PLAN_Y, 2, LID)

    drawn = plan(grid, PLAN_Y)

    assert drawn.floor is not None
    assert drawn.floor.openings == frozenset()
    assert _marks(drawn.as_text()) == []
    assert "none open" in drawn.as_text()


def test_the_lowest_course_of_a_build_says_there_is_nothing_below_it() -> None:
    drawn = plan(storey(holes=[(2, 2)]), PLATE_Y)

    assert drawn.floor is not None
    assert drawn.floor.y is None
    assert drawn.floor.openings == frozenset()
    assert f"  {FLOOR_CHARACTER}  {FLOOR_LOWEST}" in drawn.as_text()


def test_an_elevation_carries_neither_the_mark_nor_the_line() -> None:
    """A vertical drawing already shows what is beneath: the cell below is the next row down,
    in the same picture, so there is nothing for a mark or a legend line to add."""
    drawn = elevation(storey(holes=[(2, 2)]), Side.SOUTH)

    assert drawn.floor is None
    assert FLOOR_CHARACTER not in drawn.as_text()
    assert "floor" not in drawn.as_text()


def test_a_clipped_grid_drawn_in_the_whole_frame_marks_the_same_cells() -> None:
    """The reason the scan is over the frame and not over the grid's own bounds (D7)."""
    grid = storey(holes=[(2, 2)], overhang=1)
    whole = plan(grid, PLAN_Y)

    framed = plan(clip_below(grid, ROOF_Y), PLAN_Y, frame=grid.bounds())

    assert framed.floor is not None
    assert whole.floor is not None
    assert framed.floor.openings == whole.floor.openings
    assert framed.floor.y == whole.floor.y


def test_the_legend_counts_exactly_the_marks_it_drew() -> None:
    drawn = plan(storey(holes=[(1, 1), (2, 2), (3, 3)]), PLAN_Y)

    text = drawn.as_text()

    assert drawn.floor is not None
    assert len(_marks(text)) == len(drawn.floor.openings)
    assert "3 cells open" in text


def _marks(text: str) -> list[tuple[int, int]]:
    """Every (column, row) the drawn grid puts a mark in, read back off the picture itself."""
    rows = text.split("\n\n")[1].splitlines()
    found: list[tuple[int, int]] = []
    for line in rows:
        gutter, _, drawn = line.partition("  ")
        if not gutter.isdigit():
            continue
        found.extend(
            (column, int(gutter))
            for column, character in enumerate(drawn)
            if character == FLOOR_CHARACTER
        )
    return sorted(found, key=lambda cell: (cell[1], cell[0]))
