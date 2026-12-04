"""What every technique guarantees, whichever batch it landed in, and the sheet they all sit on.

The shared invariants run over a table of `(name, call)` pairs, one per registered technique, so
a technique added by a later batch inherits them by being added to the table: registered under
`Kind.TECHNIQUE` and exported under its own name, every cell it writes labelled, the same seed
giving the same states and a weighted set at another seed not, and the returned value being the
box it may have written. The table is held against the catalog, so a technique registered and not
listed here fails the suite rather than going untested.

The sheet checks are what turn "spaced so each reads on its own" into arithmetic: every placed
cell lies in exactly one row's stand, its before or after box grown by the clearance and the
headroom, those stands are pairwise disjoint, every before box is the same box, and every after
box differs from its before. The row names are held against the catalog too, which is what forces
batches two and three to add their rows. The one check that carries the sheet's repair is scale:
every row built alone draws at twenty pixels a block or more by the renderer's own arithmetic, so
the layout cannot drift back to a thumbnail without this file saying so. What a row looks like is
judged by eye against the standard in the step's plan.
"""

import random
from collections.abc import Callable
from itertools import combinations
from pathlib import Path
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.materials import MaterialSet
from baumeister.api.region import Direction, Region
from baumeister.api.techniques.depth import plinth, quoins, wall_relief
from baumeister.api.techniques.ground import apron
from baumeister.api.techniques.interior import Cluster, furnish, hearth, light_rhythm, stairwell
from baumeister.api.techniques.openings import framed_opening, window_row
from baumeister.api.techniques.roof import chimney, dormer, lean_to, roof_trim
from baumeister.api.techniques.weathering import weather
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext, load_blueprint, run_blueprint
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from baumeister.render import ImageBudget
from fixtures import techniques

Applied = Region | tuple[Region, ...]


class Case(NamedTuple):
    """One technique applied to the prepared shell with a weighted set, so a seed shows."""

    name: str
    call: Callable[[BuildContext], Applied]
    reach: int
    """How far the returned regions are grown before every written cell must lie in one: zero
    for a technique that returns the box it wrote, one for `window_row`, which returns the holes
    and frames each of them one cell around."""
    setup: Callable[[BuildContext], None] | None = None
    """What the technique needs on the shell before it runs, a roof to weather, written inside
    `prepared` so it is not counted as the technique's own writes."""
    drawn: bool = True
    """Whether the call draws from the generator at all. `light_rhythm` places one block through
    `light`, which takes one block and never a set, so its states are the same at every seed."""


SHELL: Final = Region.sized((0, 0, 0), width=13, height=5, length=7)
HOLE: Final = Region.corners((5, 1, 6), (6, 2, 6))
BAND: Final = Region.corners((0, 1, 6), (12, 2, 6))
BAY: Final = Region.corners((5, 1, 6), (7, 2, 6))

FRAME: Final = MaterialSet.of(
    ["dark_oak_log", "spruce_log"], secondary=["cobblestone_slab", "stone_brick_slab"]
)
SHUTTER: Final = "spruce_trapdoor"
STONE: Final = MaterialSet.of(["cobblestone", "mossy_cobblestone"])
FOOTING: Final = MaterialSet.of(["cobblestone", "mossy_cobblestone"], trim="cobblestone_slab")
ROOF: Final = MaterialSet.of("oak_stairs", secondary="oak_planks", trim="oak_slab")
ROOF_REGION: Final = Region.corners((-1, 5, -1), (13, 9, 7))
"""What `gable_roof` returns over the shell: eave one above the wall top and one cell outside
it, ridge four above the eave for a span of nine."""
MOSSES: Final = MaterialSet.of(["moss_block", "mossy_cobblestone"])
LEAN: Final = MaterialSet.of(["oak_stairs", "spruce_stairs"], secondary=["oak_slab", "spruce_slab"])
POSTS: Final = MaterialSet.of(["stripped_oak_log", "stripped_spruce_log"])
TRIM: Final = MaterialSet.of(
    ["dark_oak_stairs", "spruce_stairs"],
    secondary=["dark_oak_slab", "spruce_slab"],
    trim=["dark_oak_slab", "spruce_slab"],
)
STACK: Final = MaterialSet.of(
    ["bricks", "stone_bricks"],
    secondary=["mossy_stone_bricks", "stone_bricks"],
    trim="smooth_stone_slab",
    accent="brick_wall",
)
STACK_REGION: Final = Region.corners((12, 0, 2), (14, 12, 4))
DORMER_FACE: Final = Region.corners((5, 6, 7), (7, 7, 7))
CHEEKS: Final = MaterialSet.of(["cobblestone", "mossy_cobblestone"])
FLIGHT: Final = MaterialSet.of(["spruce_stairs", "oak_stairs"], secondary="spruce_planks")
RAIL: Final = MaterialSet.of(["spruce_fence", "oak_fence"])
FLIGHT_REGION: Final = Region.corners((2, 1, 2), (5, 4, 2))
LAMP: Final = "lantern[hanging=true]"
WEST_STACK: Final = Region.corners((-2, 0, 1), (0, 12, 5))
HEARTH_FACE: Final = Region.corners((0, 1, 1), (0, 2, 5))
SURROUND: Final = MaterialSet.of(
    ["dark_oak_log", "spruce_log"],
    secondary=["smooth_sandstone", "sandstone"],
    trim="dark_oak_slab",
)
COUNTER: Final = MaterialSet.of(
    [("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab"
)
COUNTER_REGION: Final = Region.corners((8, 1, 1), (11, 3, 1))
SOD: Final = MaterialSet.of(
    [("grass_block", 3), ("coarse_dirt", 1)], secondary="dirt", trim=["dirt_path", "gravel"]
)


def framed(b: BuildContext) -> Region:
    return framed_opening(b, HOLE, FRAME, outward=Direction.SOUTH, shutters=SHUTTER)


def row(b: BuildContext) -> tuple[Region, ...]:
    return window_row(b, BAND, FRAME, outward=Direction.SOUTH, reserve=BAY, shutters=SHUTTER)


def relieved(b: BuildContext) -> Region:
    return wall_relief(b, SHELL.face(Direction.SOUTH), STONE, outward=Direction.SOUTH)


def cornered(b: BuildContext) -> Region:
    return quoins(b, SHELL, STONE)


def based(b: BuildContext) -> Region:
    return plinth(b, SHELL, FOOTING, courses=2)


def roofed(b: BuildContext) -> None:
    assert api.gable_roof(b, SHELL, ROOF, ends="cobblestone") == ROOF_REGION


def mossed(b: BuildContext) -> Region:
    return weather(b, ROOF_REGION, MOSSES, chance=0.3, cluster=1, find="oak_stairs", reshape=True)


def dormered(b: BuildContext) -> Region:
    return dormer(b, DORMER_FACE, ROOF, outward=Direction.SOUTH, walls=CHEEKS)


def leaned(b: BuildContext) -> Region:
    return lean_to(b, SHELL.face(Direction.SOUTH), LEAN, outward=Direction.SOUTH, posts=POSTS)


def trimmed(b: BuildContext) -> Region:
    return roof_trim(b, ROOF_REGION, TRIM)


def stacked(b: BuildContext) -> Region:
    return chimney(b, STACK_REGION, STACK, firebox=Direction.WEST, hearth=1)


def welled(b: BuildContext) -> Region:
    return stairwell(b, FLIGHT_REGION, FLIGHT, facing=Direction.EAST, railing=RAIL)


def lit(b: BuildContext) -> tuple[Region, ...]:
    return light_rhythm(b, SHELL.inset(1), LAMP, pitch=3)


def west_stacked(b: BuildContext) -> None:
    chimney(b, WEST_STACK, STACK, firebox=Direction.EAST, hearth=1)


def fired(b: BuildContext) -> Region:
    return hearth(b, HEARTH_FACE, SURROUND, outward=Direction.EAST)


def furnished(b: BuildContext) -> Region:
    return furnish(b, COUNTER_REGION, COUNTER, cluster=Cluster.COUNTER, facing=Direction.SOUTH)


def turfed(b: BuildContext) -> Region:
    return apron(b, SHELL, SOD, path=Direction.SOUTH)


CASES: Final = (
    Case("framed_opening", framed, 0),
    Case("window_row", row, 1),
    Case("wall_relief", relieved, 0),
    Case("quoins", cornered, 0),
    Case("plinth", based, 0),
    Case("weather", mossed, 0, roofed),
    Case("dormer", dormered, 0, roofed),
    Case("lean_to", leaned, 0, roofed),
    Case("roof_trim", trimmed, 0, roofed),
    Case("chimney", stacked, 0, roofed),
    Case("stairwell", welled, 0),
    Case("hearth", fired, 0, west_stacked),
    Case("furnish", furnished, 0),
    Case("light_rhythm", lit, 0, drawn=False),
    Case("apron", turfed, 0),
)

SEEDS: Final = (1, 2, 3)


class Built(NamedTuple):
    grid: Grid
    b: BuildContext
    prepared: int
    """How many events the shell took, so a technique's own writes are the events after it."""


def prepared(seed: int = 1, setup: Callable[[BuildContext], None] | None = None) -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    api.hollow_box(b, SHELL, "cobblestone")
    if setup is not None:
        setup(b)
    return Built(grid, b, len(grid.events))


def written(place: Built) -> list[Cell]:
    return [Cell(event.x, event.y, event.z) for event in place.grid.events[place.prepared :]]


def states(place: Built) -> dict[Cell, BlockState]:
    return {cell: place.grid.get_block(*cell) for cell in written(place)}


def regions(applied: Applied) -> tuple[Region, ...]:
    return applied if isinstance(applied, tuple) else (applied,)


def test_the_table_holds_exactly_the_registered_techniques() -> None:
    assert {case.name for case in CASES} == {
        found.name for found in api.catalog(api.Kind.TECHNIQUE)
    }
    assert len({case.name for case in CASES}) == len(CASES)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_every_technique_is_registered_and_exported_under_its_own_name(case: Case) -> None:
    assert case.name in api.__all__
    assert getattr(api, case.name).__name__ == case.name
    assert api.entry(case.name).kind is api.Kind.TECHNIQUE


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_every_cell_a_technique_writes_is_labelled(case: Case) -> None:
    place = prepared(setup=case.setup)

    case.call(place.b)

    after = place.grid.events[place.prepared :]
    assert after
    assert all(event.label for event in after)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_the_same_seed_gives_the_same_states_and_another_seed_does_not(case: Case) -> None:
    def run(seed: int) -> dict[Cell, BlockState]:
        place = prepared(seed, case.setup)
        case.call(place.b)
        return states(place)

    assert run(SEEDS[0]) == run(SEEDS[0])
    if case.drawn:
        assert any(run(SEEDS[0]) != run(other) for other in SEEDS[1:])
    else:
        assert all(run(SEEDS[0]) == run(other) for other in SEEDS[1:])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.name)
def test_a_technique_returns_the_box_it_may_have_written(case: Case) -> None:
    place = prepared(setup=case.setup)

    applied = case.call(place.b)

    boxes = [region.outset(case.reach) for region in regions(applied)]
    assert boxes
    for cell in written(place):
        assert any(cell in box for box in boxes), cell


SHEET: Final = Path("fixtures/techniques.py")
SHEET_SEED: Final = 1
OTHER_SEED: Final = 2
LEGIBLE: Final = 20
"""Pixels a block, the least a row's own pictures may draw at."""


def sheet(seed: int = SHEET_SEED) -> Grid:
    return run_blueprint(load_blueprint(SHEET), seed)


def translated(grid: Grid, box: Region) -> dict[Cell, BlockState]:
    """The cells inside `box`, keyed from the box's own minimum corner."""
    return {
        Cell(cell.x - box.min.x, cell.y - box.min.y, cell.z - box.min.z): state
        for cell, state in grid.blocks()
        if cell in box
    }


def test_the_sheet_loads_at_version_one_and_builds() -> None:
    loaded = load_blueprint(SHEET)

    grid = run_blueprint(loaded, SHEET_SEED)

    assert callable(loaded.build)
    assert len(grid) > 0


def test_the_sheet_has_exactly_one_row_per_registered_technique() -> None:
    names = [row.name for row in techniques.ROWS]

    assert set(names) == {found.name for found in api.catalog(api.Kind.TECHNIQUE)}
    assert len(names) == len(set(names))


def test_every_cell_on_the_sheet_lies_in_one_rows_stand_and_the_stands_stand_clear() -> None:
    """ "Spaced so each reads on its own", as arithmetic: the stands of the before and after
    boxes are pairwise disjoint, and nothing is placed outside all of them."""
    grid = sheet()
    boxes = [techniques.stand(box) for row in techniques.ROWS for box in (row.before, row.after)]

    for first, second in combinations(boxes, 2):
        assert not (set(first.cells()) & set(second.cells())), (first, second)
    for cell, _ in grid.blocks():
        assert sum(1 for box in boxes if cell in box) == 1, cell
    bounds = grid.bounds()
    assert bounds is not None and bounds.min.y == 0


def test_every_before_box_is_the_same_plain_box_and_every_after_box_differs_from_it() -> None:
    """Read over the stands, because a relief, a plinth and a roof write outside the box they
    are given and leave the box itself as it was."""
    grid = sheet()
    plain = translated(grid, techniques.ROWS[0].before)

    for row in techniques.ROWS:
        if row.prepare is techniques.nothing:
            assert translated(grid, row.before) == plain, row.name
        before = translated(grid, techniques.stand(row.before))
        after = translated(grid, techniques.stand(row.after))
        assert after != before, row.name


def test_a_rows_prepare_writes_the_same_thing_on_both_boxes() -> None:
    """A row's door or roof is the same door or roof on both boxes, so the difference between
    the pair is the technique and nothing else. Read before the technique runs, because a
    chimney opens a firebox through the wall and a dormer cuts the roof."""
    for row in techniques.ROWS:
        grid = Grid()
        b = BuildContext(grid, random.Random(SHEET_SEED), default_registry())
        for box in (row.before, row.after):
            api.hollow_box(b, box, techniques.WALL)
            row.prepare(b, box)

        before = translated(grid, techniques.stand(row.before))
        after = translated(grid, techniques.stand(row.after))
        assert before == after, row.name


def test_nothing_on_the_sheet_is_placed_raw() -> None:
    grid = sheet()

    assert all(event.label for event in grid.events)


def test_the_sheet_holds_the_same_states_at_every_seed_but_for_the_seeded_after_boxes() -> None:
    first, second = sheet(SHEET_SEED), sheet(OTHER_SEED)

    for row in techniques.ROWS:
        for box in (row.before, row.after):
            if box is row.after and row.seeded:
                continue
            stood = techniques.stand(box)
            assert translated(first, stood) == translated(second, stood), row.name


def test_a_seeded_rows_after_box_really_does_differ_between_seeds() -> None:
    """The `seeded` flag is honest: a row that claims to draw from the generator shows it."""
    first, second = sheet(SHEET_SEED), sheet(OTHER_SEED)

    for row in techniques.ROWS:
        if not row.seeded:
            continue
        stood = techniques.stand(row.after)
        assert translated(first, stood) != translated(second, stood), row.name


def row_alone(row: techniques.Row, seed: int = SHEET_SEED) -> Grid:
    grid = Grid()
    techniques.build_row(BuildContext(grid, random.Random(seed), default_registry()), row)
    return grid


@pytest.mark.parametrize("row", techniques.ROWS, ids=lambda row: row.name)
def test_every_row_on_its_own_draws_at_twenty_pixels_a_block_or_more(row: techniques.Row) -> None:
    """The sheet's repair as arithmetic, with no Node: the scale `render_sheet` earns for a row
    is the renderer's own budget over that row's bounding box."""
    bounds = row_alone(row).bounds()

    assert bounds is not None
    assert ImageBudget.of(bounds.size).pixels_per_block >= LEGIBLE
    assert all(
        cell in techniques.stand(row.before) or cell in techniques.stand(row.after)
        for cell, _ in row_alone(row).blocks()
    )
