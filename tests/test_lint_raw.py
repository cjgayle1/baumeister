"""The one lint number that is about who wrote a build, and the laundering it refuses.

`replace` and `scatter` are registered primitives, so their rewrite of a cell stamps their own
name on it. Under a last-event reading a blueprint could raw-fill a wall and then `replace` it
with the block it already holds, and the fill would launder itself into looking API-native. Every
cell is attributed to the **first** event that placed something there, so it cannot (A2, DP35),
and the centre of this file is the test that proves it.

Grids are built through a `BuildContext` the way `tests/test_api_postprocess.py:43` builds one,
because the label is a property of how a cell was written and there is no other way to write one.
"""

import random
from typing import NamedTuple

from baumeister.api.materials import MaterialSet
from baumeister.api.postprocess import replace, scatter
from baumeister.api.region import Region
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.lint import RAW_CEILING, raw_share
from baumeister.registry import default_registry

WALL = Region.corners((0, 0, 0), (4, 0, 4))
"""Twenty-five cells, so a share reads as a round number and a stray cell is visible."""

STONE = "cobblestone"
OTHER = "stone_bricks"


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


def built() -> Built:
    grid = Grid()
    return Built(grid, BuildContext(grid, random.Random(0), default_registry()))


def raw_wall(where: Built) -> None:
    """Twenty-five cells placed by hand, the way P1's verbs place them."""
    for cell in WALL.cells():
        where.b.set_block(cell.x, cell.y, cell.z, STONE)


def native_wall(where: Built) -> None:
    """The same twenty-five cells, placed through a registered primitive."""
    with where.b.labelled("box"):
        for cell in WALL.cells():
            where.b.set_block(cell.x, cell.y, cell.z, STONE)


def test_a_wall_written_by_hand_is_entirely_raw() -> None:
    where = built()
    raw_wall(where)

    share = raw_share(where.grid.events, where.grid)

    assert (share.cells, share.raw, share.stray) == (25, 25, 0)
    assert share.share == 1.0
    assert share.over


def test_a_wall_written_by_a_primitive_is_not_raw_at_all() -> None:
    where = built()
    native_wall(where)

    share = raw_share(where.grid.events, where.grid)

    assert (share.cells, share.raw) == (25, 0)
    assert share.share == 0.0
    assert not share.over


def test_replacing_a_raw_fill_with_itself_launders_nothing() -> None:
    """The test this whole reduction exists for (A2).

    `replace` is a primitive, so it stamps "replace" on every cell it rewrites. A last-event
    reading of the same events reports this wall as 0 percent raw. A first-event reading reports
    it as 100 percent, which is what it is: the author placed twenty-five cells by hand and then
    asked for the block they already held.
    """
    where = built()
    raw_wall(where)
    replace(where.b, WALL, STONE, STONE)

    share = raw_share(where.grid.events, where.grid)

    assert share.raw == 25
    assert share.share == 1.0
    assert _last_label_share(where.grid) == 0.0


def test_scattering_over_a_raw_fill_launders_nothing_either() -> None:
    where = built()
    raw_wall(where)
    scatter(where.b, WALL, OTHER, chance=1.0)

    share = raw_share(where.grid.events, where.grid)

    assert share.raw == 25
    assert share.share == 1.0


def test_a_primitive_wall_that_is_later_replaced_is_still_not_raw() -> None:
    where = built()
    native_wall(where)
    replace(where.b, WALL, STONE, OTHER)

    share = raw_share(where.grid.events, where.grid)

    assert share.raw == 0
    assert share.share == 0.0


def test_a_cell_raw_cleared_to_air_and_then_built_on_is_not_raw() -> None:
    """An air write is a removal, not a placement (DP35). Without this a blueprint that clears
    its site by hand reads as entirely raw however it builds afterwards."""
    where = built()
    where.b.set_block(0, 0, 0, STONE)
    where.b.set_block(0, 0, 0, "air")
    native_wall(where)

    share = raw_share(where.grid.events, where.grid)

    assert (share.cells, share.raw) == (25, 0)


def test_a_cell_written_by_hand_and_then_cleared_is_in_neither_half_of_the_share() -> None:
    where = built()
    native_wall(where)
    where.b.set_block(9, 9, 9, STONE)
    where.b.set_block(9, 9, 9, "air")

    share = raw_share(where.grid.events, where.grid)

    assert (share.cells, share.raw, share.stray) == (25, 0, 0)


def test_the_histogram_says_which_blocks_the_author_placed_by_hand() -> None:
    """The D3 signal proper: which primitive or technique the vocabulary was missing."""
    where = built()
    native_wall(where)
    for z in range(3):
        where.b.set_block(0, 1, z, OTHER)
    where.b.set_block(1, 1, 0, "oak_planks")

    share = raw_share(where.grid.events, where.grid)

    assert share.by_block[0] == (BlockState(OTHER).name, 3)
    assert dict(share.by_block)[BlockState("oak_planks").name] == 1


def test_a_cell_the_events_cannot_account_for_is_stray_and_never_raised_on() -> None:
    where = built()
    raw_wall(where)
    where.grid.set_block(0, 5, 0, BlockState(STONE))
    events = where.grid.events[:-1]

    share = raw_share(events, where.grid)

    assert share.stray == 1
    assert share.cells == 25


def test_the_share_is_measured_against_the_d3_ceiling_and_never_fails_on_it() -> None:
    where = built()
    native_wall(where)
    where.b.set_block(0, 1, 0, STONE)

    share = raw_share(where.grid.events, where.grid)

    assert share.ceiling == RAW_CEILING
    assert share.raw == 1
    assert share.share <= RAW_CEILING
    assert not share.over


def test_an_events_log_with_nothing_in_it_is_an_answer() -> None:
    where = built()
    raw_wall(where)

    share = raw_share((), where.grid)

    assert (share.cells, share.raw, share.stray) == (0, 0, 25)
    assert share.share == 0.0


def test_the_share_of_an_empty_build_is_zero_and_not_a_division_by_zero() -> None:
    share = raw_share((), Grid())

    assert (share.cells, share.raw, share.stray) == (0, 0, 0)
    assert share.share == 0.0


def test_a_blueprint_that_built_away_from_the_origin_is_measured_in_build_space() -> None:
    """The events are in the author's own world coordinates and the grid is in build space, and
    a constant offset between them would produce a plausible percentage that is simply false."""
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    for cell in WALL.cells():
        b.set_block(cell.x + 1000, cell.y - 40, cell.z - 700, STONE)

    share = raw_share(grid.events, grid)

    assert (share.cells, share.raw, share.stray) == (25, 25, 0)
    assert min(tuple(finding.cell) for finding in share.first) == (0, 0, 0)


def test_the_location_limit_caps_the_raw_cells_a_share_keeps() -> None:
    where = built()
    raw_wall(where)

    assert len(raw_share(where.grid.events, where.grid, locations=4).first) == 4
    assert len(raw_share(where.grid.events, where.grid, locations=0).first) == 25


def _last_label_share(grid: Grid) -> float:
    """What a naive reading of the same events would report: the label of the last write.

    Here to make the laundering concrete rather than described. Nothing in `src/` computes this.
    """
    labels: dict[Cell, str | None] = {}
    for event in grid.events:
        labels[Cell(event.x, event.y, event.z)] = event.label
    placed = [labels[cell] for cell, _ in grid.blocks()]
    return sum(1 for label in placed if label is None) / len(placed)


def test_materials_and_the_label_stack_are_the_only_two_ways_a_cell_gets_one() -> None:
    """A guard on the fixture rather than on the code: if `labelled` stops labelling, the
    laundering tests above would pass for the wrong reason."""
    where = built()
    native_wall(where)
    MaterialSet.of(STONE)

    assert {event.label for event in where.grid.events} == {"box"}
