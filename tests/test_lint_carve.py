"""The carve share, both directions of D6: every general way of emptying a filled cell counts,
and every cutter does not.

The counted direction is the workaround the P3 gate author used three times: a one-cell
`box(..., "air")` through a plinth the raw share cannot see. The not-counted direction is what
keeps the number honest: `stairwell`, `hearth`, `chimney`, `dormer`, `doorway` and `wall_relief`
empty cells as their documented job, and counting them would report every stairwell as a
workaround. The exemption list itself is held against the catalog, so a renamed or removed
cutter fails here instead of quietly miscounting.

Grids are built through a `BuildContext` the way `tests/test_lint_raw.py` builds one, because the
label is a property of how a cell was written and there is no other way to write one.
"""

import random
from collections.abc import Callable
from typing import Final, NamedTuple, cast

import pytest

from baumeister.api.massing import box, walls
from baumeister.api.openings import door, doorway
from baumeister.api.region import Direction, Region
from baumeister.api.registration import catalog
from baumeister.api.techniques.depth import plinth
from baumeister.api.techniques.openings import framed_opening
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.lint import CUTTERS, carve_share, lint_build, lint_text
from baumeister.lint.raw import raw_share
from baumeister.lint.text import summary
from baumeister.registry import default_registry

GridFactory = Callable[[str], Grid]

SHELL: Final = Region.sized((0, 0, 0), width=9, height=5, length=7)
BAY: Final = Region.corners((4, 1, 0), (4, 2, 0))
"""The door-sized hole in the south face, one cell across and two courses tall."""
PLINTH_CELL: Final = Region.sized((4, 0, -1), width=1, height=1, length=1)
"""The plinth cell standing in front of the bay, at grade."""
ONE: Final = Region.sized((1, 1, 1), width=1, height=1, length=1)
CUBE: Final = Region.sized((0, 0, 0), width=3, height=3, length=3)
WALL_RUN: Final = 25

STONE: Final = "cobblestone"
PLINTH_STONE: Final = "andesite"
FRAME: Final = "spruce_log"
GLASS: Final = "glass_pane"
OFF_X, OFF_Y, OFF_Z = 1000, -40, -700


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


def built() -> Built:
    grid = Grid()
    return Built(grid, BuildContext(grid, random.Random(0), default_registry()))


def shell(where: Built, *, reserve: Region | None = None) -> None:
    walls(where.b, SHELL, STONE)
    plinth(where.b, SHELL, PLINTH_STONE, courses=1, reserve=reserve)


def solid(where: Built) -> None:
    box(where.b, CUBE, STONE)


def test_a_one_cell_box_through_the_plinth_is_the_whole_counted_share() -> None:
    """The work order's case: `box` is a registered primitive, so the raw share reads the plinth
    cell as attributed and never sees the hole the author cut through it."""
    where = built()
    shell(where)

    box(where.b, PLINTH_CELL, "air")

    share = carve_share(where.grid.events)
    assert (share.cells, share.carved, share.cut) == (len(where.grid), 1, 0)
    assert share.by_verb == (("box", 1),)
    assert share.first[0].detail == "box"


def test_the_counted_finding_renders_in_both_frames() -> None:
    where = built()
    shell(where)
    box(where.b, PLINTH_CELL, "air")

    carved = carve_share(where.grid.events).first[0]
    origin = Cell(10, 20, 30)

    written = carved.as_dict(origin)
    blueprint = cast(dict[str, int], written["blueprint"])
    assert (written["x"], written["y"], written["z"]) == (
        carved.cell.x,
        carved.cell.y,
        carved.cell.z,
    )
    assert (blueprint["x"], blueprint["y"], blueprint["z"]) == (
        carved.cell.x + origin.x,
        carved.cell.y + origin.y,
        carved.cell.z + origin.z,
    )


def test_the_work_order_bay_opened_with_the_vocabulary_is_not_counted() -> None:
    """The same hole cut by `doorway` instead of `box`: seen, not counted, and the plinth is
    reserved rather than cut back afterwards."""
    where = built()
    shell(where, reserve=BAY)

    doorway(where.b, BAY)
    door(where.b, (4, 1, 0), Direction.SOUTH)
    framed_opening(where.b, BAY, FRAME, outward=Direction.SOUTH, glazing=None)

    share = carve_share(where.grid.events)
    assert (share.cells, share.carved, share.cut) == (len(where.grid), 0, 2)
    assert share.by_verb == ()


def test_a_framed_opening_with_glazing_never_reaches_the_share() -> None:
    """A framed opening fills the hole rather than emptying it, so there is nothing to excuse."""
    where = built()
    walls(where.b, SHELL, STONE)

    framed_opening(where.b, BAY, FRAME, outward=Direction.SOUTH, glazing=GLASS)

    share = carve_share(where.grid.events)
    assert (share.carved, share.cut) == (0, 0)


@pytest.mark.parametrize(
    ("writer", "verb"),
    [
        ("set_block", "raw"),
        ("fill", "raw"),
        ("box", "box"),
        ("helper", "cut_door"),
    ],
    ids=["set_block", "fill", "box", "helper"],
)
def test_every_general_way_of_emptying_a_filled_cell_is_counted(writer: str, verb: str) -> None:
    where = built()
    solid(where)

    if writer == "set_block":
        where.b.set_block(1, 1, 1, "air")
    elif writer == "fill":
        where.b.fill(1, 1, 1, 1, 1, 1, "air")
    elif writer == "helper":
        with where.b.labelled("cut_door"):
            where.b.set_block(1, 1, 1, "air")
    else:
        box(where.b, ONE, "air")

    share = carve_share(where.grid.events)
    assert share.carved == 1
    assert share.by_verb == ((verb, 1),)


@pytest.mark.parametrize("cutter", sorted(CUTTERS))
def test_every_cutter_is_exempt(cutter: str) -> None:
    where = built()
    solid(where)

    with where.b.labelled(cutter):
        where.b.set_block(1, 1, 1, "air")

    share = carve_share(where.grid.events)
    assert (share.carved, share.cut) == (0, 1)


def test_the_cutter_list_is_honest_against_the_catalog() -> None:
    names = {found.name for found in catalog()}

    assert names >= CUTTERS
    assert not CUTTERS & {
        "box",
        "hollow_box",
        "walls",
        "floor",
        "ceiling",
        "beam",
        "pillar",
        "frame",
        "replace",
        "scatter",
    }


def test_air_into_a_cell_that_holds_nothing_is_not_a_carve() -> None:
    """Clearing a site that was never built on reads as zero, in `carved` and in `cut`."""
    where = built()
    solid(where)

    where.b.set_block(10, 10, 10, "air")

    share = carve_share(where.grid.events)
    assert (share.cells, share.carved, share.cut) == (CUBE.volume, 0, 0)


def test_a_carve_that_is_refilled_still_counts() -> None:
    """The refill is usually the thing the vocabulary lacked (D6)."""
    where = built()
    solid(where)

    box(where.b, ONE, "air")
    box(where.b, ONE, STONE)

    share = carve_share(where.grid.events)
    assert (share.cells, share.carved, share.cut) == (CUBE.volume, 1, 0)


def test_a_cell_carved_twice_is_one_cell_under_its_first_counted_verb() -> None:
    where = built()
    solid(where)

    box(where.b, ONE, "air")
    box(where.b, ONE, STONE)
    where.b.set_block(1, 1, 1, "air")

    share = carve_share(where.grid.events)
    assert share.carved == 1
    assert share.by_verb == (("box", 1),)


def test_a_cell_cut_and_then_carved_is_carved_and_not_cut() -> None:
    where = built()
    solid(where)

    with where.b.labelled("doorway"):
        where.b.set_block(1, 1, 1, "air")
    box(where.b, ONE, STONE)
    box(where.b, ONE, "air")

    share = carve_share(where.grid.events)
    assert (share.carved, share.cut) == (1, 0)
    assert share.by_verb == (("box", 1),)


def test_an_events_log_with_nothing_in_it_is_all_zeros() -> None:
    share = carve_share(())

    assert (share.cells, share.carved, share.cut) == (0, 0, 0)
    assert share.by_verb == ()
    assert share.first == ()
    assert share.share == 0.0


def test_a_build_away_from_the_origin_reads_in_the_same_frame_the_raw_share_walks_in() -> None:
    """The events are in the author's own world coordinates; both shares rebase onto the minimum
    corner of what the events leave occupied, so a carve and a raw cell at one place print one
    coordinate."""
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    for cell in Region.sized((0, 0, 0), width=5, height=1, length=5).cells():
        b.set_block(cell.x + OFF_X, cell.y + OFF_Y, cell.z + OFF_Z, STONE)
    b.set_block(1002, OFF_Y, OFF_Z, "air")

    share = carve_share(grid.events)

    assert (share.cells, share.carved, share.cut) == (24, 1, 0)
    assert share.first[0].cell == Cell(2, 0, 0)
    assert share.first[0].detail == "raw"
    placed = raw_share(grid.events, grid)
    assert placed.first[0].cell == Cell(0, 0, 0)


def test_the_location_limit_caps_first_and_zero_keeps_every_one() -> None:
    where = built()
    solid(where)
    for x in range(0, 3):
        for z in range(0, 3):
            where.b.set_block(x, 1, z, "air")

    assert len(carve_share(where.grid.events, locations=4).first) == 4
    assert len(carve_share(where.grid.events, locations=0).first) == 9


def test_the_p4_gate_cottage_carves_nothing_the_vocabulary_does_not_excuse(
    fixture_grid: GridFactory,
) -> None:
    share = carve_share(fixture_grid("cottage_p4").events)

    assert (share.cells, share.carved, share.cut) == (1435, 0, 29)


def test_the_text_names_the_verb_and_the_cut_cells_and_sits_above_the_raw_block(
    fixture_grid: GridFactory,
) -> None:
    grid = fixture_grid("cottage")

    lines = lint_text(lint_build(grid, events=grid.events)).splitlines()

    start = next(index for index, line in enumerate(lines) if line.startswith("carve:"))
    raw = next(index for index, line in enumerate(lines) if line.startswith("raw:"))
    assert lines[start] == (
        "carve: 16 of 1800 cells (0.9%) emptied after they were filled; 40 more cut by the cutters"
    )
    assert lines[start + 1] == "  box 16"
    assert start < raw


def test_the_text_without_shares_is_the_headline_and_the_nine_alone(
    fixture_grid: GridFactory,
) -> None:
    grid = fixture_grid("cottage")
    for events in (grid.events, None):
        report = lint_build(grid, events=events)
        bare = lint_text(report, shares=False).splitlines()
        whole = lint_text(report).splitlines()

        assert not any(line.startswith(("raw:", "carve:")) for line in bare)
        assert len(bare) == 1 + sum(
            1 if check.clean else max(1, len(check.first)) for check in report.checks
        )
        assert whole[: len(bare)] == bare
        assert whole[len(bare)].startswith("carve:")
        assert any(line.startswith("raw:") for line in whole[len(bare) :])


def test_the_summary_ends_with_the_carve_clause_after_the_raw_clause(
    fixture_grid: GridFactory,
) -> None:
    grid = fixture_grid("cottage")

    line = summary(lint_build(grid, events=grid.events))

    assert line.endswith("; carve 0.9% of 1800 cells")
    assert line.index("; raw ") < line.index("; carve ")
    assert summary(lint_build(grid)).endswith("; carve not measured")
