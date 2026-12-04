"""Clipping, twice over: the rules on grids small enough to count by eye, the totals on the
fixtures.

The partition assertion is the one that earns its place. An off-by-one in the direction of a
comparison still produces a plausible-looking half, and only counting both halves and the cut
course back up to the whole build catches it.
"""

from collections.abc import Callable

from baumeister.block import BlockState
from baumeister.grid import Cell, Grid
from baumeister.views import Side, clip_below, clip_half

GridFactory = Callable[[str], Grid]

STONE = BlockState("stone")
PLANKS = BlockState("oak_planks")

HUT_CUT_Y = 4
HUT_SECTION_Z = 3
GATE_SECTION_Z = 9


def column() -> Grid:
    grid = Grid()
    for y in range(5):
        grid.set_block(0, y, 0, STONE)
    return grid


def slab() -> Grid:
    grid = Grid()
    grid.fill(-2, 0, -2, 2, 0, 2, STONE)
    return grid


def test_clip_below_keeps_strictly_below_the_named_course() -> None:
    clipped = clip_below(column(), 3)

    assert len(clipped) == 3
    assert (0, 2, 0) in clipped
    assert (0, 3, 0) not in clipped


def test_clip_below_keeps_the_coordinates_a_cell_already_had() -> None:
    grid = Grid()
    grid.set_block(5, 1, -7, STONE)
    grid.set_block(5, 9, -7, PLANKS)

    clipped = clip_below(grid, HUT_CUT_Y)

    assert [cell for cell, _ in clipped.blocks()] == [Cell(5, 1, -7)]
    assert clipped.get_block(5, 1, -7) == STONE


def test_clip_below_at_the_bottom_course_empties_the_grid_without_raising() -> None:
    clipped = clip_below(column(), 0)

    assert len(clipped) == 0
    assert clipped.bounds() is None


def test_a_side_removes_its_own_half_and_the_cut_course_with_it() -> None:
    south = clip_half(slab(), Side.SOUTH, 0)
    north = clip_half(slab(), Side.NORTH, 0)

    assert {cell.z for cell, _ in south.blocks()} == {-2, -1}
    assert {cell.z for cell, _ in north.blocks()} == {1, 2}


def test_east_and_west_cut_the_x_axis() -> None:
    east = clip_half(slab(), Side.EAST, 0)
    west = clip_half(slab(), Side.WEST, 0)

    assert {cell.x for cell, _ in east.blocks()} == {-2, -1}
    assert {cell.x for cell, _ in west.blocks()} == {1, 2}


def test_the_two_halves_of_one_coordinate_partition_the_build() -> None:
    grid = slab()
    south = clip_half(grid, Side.SOUTH, 0)
    north = clip_half(grid, Side.NORTH, 0)
    cut = [cell for cell, _ in grid.blocks() if cell.z == 0]

    kept = {cell for cell, _ in south.blocks()} | {cell for cell, _ in north.blocks()}

    assert len(south) + len(north) + len(cut) == len(grid)
    assert len(kept) == len(south) + len(north)


def test_the_hut_loses_its_roof_and_both_eaves(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")

    clipped = clip_below(hut, HUT_CUT_Y)
    bounds = clipped.bounds()

    assert len(hut) == 222
    assert len(clipped) == 141
    assert bounds is not None
    assert (bounds.min, bounds.max) == (Cell(0, 0, -2), Cell(6, 3, 6))


def test_the_hut_halves_add_back_up_to_the_hut(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")

    south = clip_half(hut, Side.SOUTH, HUT_SECTION_Z)
    north = clip_half(hut, Side.NORTH, HUT_SECTION_Z)
    cut = [cell for cell, _ in hut.blocks() if cell.z == HUT_SECTION_Z]

    assert (len(south), len(north), len(cut)) == (110, 90, 22)
    assert len(south) + len(north) + len(cut) == len(hut)


def test_the_gate_fixture_sections_at_its_own_default(fixture_grid: GridFactory) -> None:
    gate = fixture_grid("gate_p1")

    south = clip_half(gate, Side.SOUTH, GATE_SECTION_Z)

    assert len(gate) == 46
    assert len(south) == 22
