"""What the four roof families guarantee about the grid they wrote.

The spread is the footprints a roof has to survive: square, long on x, long on z, even on both
axes, odd on both, one at negative coordinates and one two cells across. Each is crossed with a
pitch of one and two and an overhang of nought and one. No property-testing library is installed
and none is being added, so a property here is a loop over that spread, as
`tests/test_api_region.py` states its own.

Two of these carry the step. "Every column of the footprint holds one unbroken run of cells" is
roof coverage stated as arithmetic, and it is what catches a holed roof. "Every stair points
uphill" is the plan's reading of the launch note's down-slope, and it is what would catch a roof
built inverted: `facing` on a stair names the side its full-height part is on, so a slope falling
north carries `facing=south`.

Nothing here computes a stair's `shape`. The `paste`-marked cases at the bottom are where the
game is asked whether the finalizer's corners are its corners, which is the only oracle a hip has.
"""

import random
from collections.abc import Mapping
from itertools import pairwise
from pathlib import Path
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.materials import Materials, MaterialSet
from baumeister.api.region import Direction, Region
from baumeister.api.roofs import (
    BadRoof,
    Ridge,
    RoofPlan,
    flat_roof,
    gable_roof,
    hip_roof,
    shed_roof,
)
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext, load_blueprint, run_blueprint
from baumeister.drop import DATA_VERSION
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.registry import ShapeFamily, default_registry
from baumeister.schematic import Size, relative_cells
from fixtures.paste import GROUND_Y, PasteSession, mismatches

SQUARE: Final = Region.sized((0, 0, 0), width=7, height=4, length=7)
LONG: Final = Region.sized((0, 0, 0), width=13, height=4, length=7)
DEEP: Final = Region.sized((0, 0, 0), width=7, height=4, length=13)
EVEN: Final = Region.sized((0, 0, 0), width=8, height=4, length=6)
ODD: Final = Region.sized((0, 0, 0), width=9, height=5, length=5)
NEGATIVE: Final = Region.corners((-9, -4, -12), (-3, -1, -6))
NARROW: Final = Region.sized((0, 0, 0), width=2, height=4, length=9)

SPREAD: Final = (SQUARE, LONG, DEEP, EVEN, ODD, NEGATIVE, NARROW)
"""Every footprint a roof has to survive, the two-cell span included."""

PITCHES: Final = (1, 2)
OVERHANGS: Final = (0, 1)

ROOF: Final = MaterialSet.of("oak_stairs", secondary="oak_planks", trim="stripped_oak_log")
WALL: Final = "cobblestone"
OWNED: Final = ("north", "south", "east", "west", "up", "shape", "hinge")

GABLE: Final = "gable_roof"
HIP: Final = "hip_roof"
SHED: Final = "shed_roof"
FLAT: Final = "flat_roof"

FAMILIES: Final = (GABLE, HIP, SHED, FLAT)
PITCHED: Final = (GABLE, HIP, SHED)
"""The three that take a pitch. A flat roof has one course and no rise, so it takes none."""


class Built(NamedTuple):
    grid: Grid
    written: Region


def roof(
    name: str,
    region: Region,
    *,
    materials: Materials = ROOF,
    seed: int = 0,
    pitch: int = 1,
    overhang: int = 1,
    ridge: Ridge | None = None,
    ends: Materials | None = None,
    fall: Direction = Direction.SOUTH,
) -> Built:
    """One call shape over all four families, so one loop drives the whole spread.

    Written out rather than unpacked from a mapping: each family takes the parameters it has,
    and `flat_roof` has neither a pitch nor a fall.
    """
    grid = Grid()
    context = BuildContext(grid, random.Random(seed), default_registry())
    if name == GABLE:
        written = gable_roof(
            context, region, materials, pitch=pitch, overhang=overhang, ridge=ridge, ends=ends
        )
    elif name == HIP:
        written = hip_roof(context, region, materials, pitch=pitch, overhang=overhang)
    elif name == SHED:
        written = shed_roof(
            context, region, materials, fall=fall, pitch=pitch, overhang=overhang, ends=ends
        )
    else:
        written = flat_roof(context, region, materials, overhang=overhang)
    return Built(grid, written)


def columns(grid: Grid) -> dict[tuple[int, int], list[int]]:
    """Every column the roof wrote in, and the heights it wrote there, ascending."""
    found: dict[tuple[int, int], list[int]] = {}
    for cell, _ in grid.blocks():
        found.setdefault((cell.x, cell.z), []).append(cell.y)
    return {column: sorted(heights) for column, heights in found.items()}


def tops(grid: Grid) -> dict[tuple[int, int], int]:
    return {column: heights[-1] for column, heights in columns(grid).items()}


def footprint_of(region: Region, overhang: int) -> set[tuple[int, int]]:
    grown = region.outset(overhang, y=0)
    return {
        (x, z)
        for x in range(grown.min.x, grown.max.x + 1)
        for z in range(grown.min.z, grown.max.z + 1)
    }


def states(grid: Grid) -> dict[Cell, str]:
    return {cell: str(state) for cell, state in grid.blocks()}


def stairs_at(grid: Grid) -> dict[Cell, BlockState]:
    registry = default_registry()
    return {
        cell: state
        for cell, state in grid.blocks()
        if registry.family(state.name) is ShapeFamily.STAIRS
    }


def facings(grid: Grid) -> set[str | None]:
    return {state.get("facing") for state in stairs_at(grid).values()}


def a_line(cells: set[tuple[int, int]]) -> bool:
    """One cell thick on x or on z, which is what a ridge or a hip's cap has to be."""
    return len({x for x, _ in cells}) == 1 or len({z for _, z in cells}) == 1


def end_columns(region: Region) -> list[tuple[int, int]]:
    """The two end planes of a default gable: the region's own ends of the ridge axis."""
    if region.width >= region.length:
        return [
            (x, z)
            for x in dict.fromkeys((region.min.x, region.max.x))
            for z in range(region.min.z, region.max.z + 1)
        ]
    return [
        (x, z)
        for z in dict.fromkeys((region.min.z, region.max.z))
        for x in range(region.min.x, region.max.x + 1)
    ]


def hip_rings(width: int, length: int) -> tuple[int, bool]:
    """How many times a hip steps in before its last course, and whether that course is a cap."""
    index = 0
    while min(width - 2 * index, length - 2 * index) >= 3:
        index += 1
    return index, min(width - 2 * index, length - 2 * index) == 1


def predicted_top(name: str, region: Region, pitch: int, overhang: int) -> int:
    """Where the roof tops out, read straight off the plan's per-family course table."""
    base = region.max.y + 1
    grown = region.outset(overhang, y=0)
    if name == FLAT:
        return base
    if name == SHED:
        return base + grown.length * pitch - 1
    if name == HIP:
        rings, capped = hip_rings(grown.width, grown.length)
        return base + rings * pitch if capped else base + rings * pitch + pitch - 1
    span = grown.length if grown.width >= grown.length else grown.width
    half = span // 2
    return base + half * pitch if span % 2 else base + half * pitch - 1


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_a_roof_sits_on_the_walls_and_every_cell_is_inside_what_it_returned(
    name: str, region: Region, pitch: int, overhang: int
) -> None:
    place = roof(name, region, pitch=pitch, overhang=overhang)

    assert place.written.min.y == region.max.y + 1
    for cell, _ in place.grid.blocks():
        assert cell in place.written


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_a_roof_covers_every_column_of_its_footprint_and_no_other(
    name: str, region: Region, pitch: int, overhang: int
) -> None:
    """Roof coverage as arithmetic: no column skipped, none outside, no hole in a column."""
    place = roof(name, region, pitch=pitch, overhang=overhang)

    written = columns(place.grid)
    assert set(written) == footprint_of(region, overhang)
    for heights in written.values():
        assert heights == list(range(heights[0], heights[-1] + 1))


@pytest.mark.parametrize("name", PITCHED)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_every_skin_cell_is_a_stair_but_for_one_capping_line_at_the_top(
    name: str, region: Region, pitch: int, overhang: int
) -> None:
    place = roof(name, region, pitch=pitch, overhang=overhang)

    skin = tops(place.grid)
    stairs = stairs_at(place.grid)
    caps = {column for column, y in skin.items() if Cell(column[0], y, column[1]) not in stairs}
    assert skin
    if caps:
        assert all(skin[column] == max(skin.values()) for column in caps)
        assert a_line(caps)


@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_a_flat_roof_is_one_course_and_orients_nothing(region: Region, overhang: int) -> None:
    """It has no slope, so it writes no facing even when its primary role is a stair block."""
    place = roof(FLAT, region, overhang=overhang)

    assert place.written.height == 1
    assert {state.properties for _, state in place.grid.blocks()} == {()}


@pytest.mark.parametrize("name", PITCHED)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_every_stair_points_uphill_and_never_downhill(
    name: str, region: Region, pitch: int, overhang: int
) -> None:
    """The property that catches an inverted roof. The column a stair faces is never lower than
    the stair, and the column behind it is never higher. A column outside the footprint says
    nothing either way, which is what the eave of every roof and the high edge of a shed are."""
    place = roof(name, region, pitch=pitch, overhang=overhang)

    skin = tops(place.grid)
    for cell, state in stairs_at(place.grid).items():
        facing = state.get("facing")
        assert facing is not None
        step = Direction(facing).step
        assert skin[(cell.x, cell.z)] == cell.y
        uphill = skin.get((cell.x + step[0], cell.z + step[2]))
        downhill = skin.get((cell.x - step[0], cell.z - step[2]))
        if uphill is not None:
            assert uphill >= cell.y
        if downhill is not None:
            assert downhill <= cell.y


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
def test_no_roof_writes_a_state_the_finalizer_owns(name: str, region: Region, pitch: int) -> None:
    place = roof(name, region, pitch=pitch)

    for _, state in place.grid.blocks():
        for owned in OWNED:
            assert state.get(owned) is None


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_an_overhang_grows_the_roof_by_exactly_that_much_on_all_four_sides(
    name: str, region: Region, overhang: int
) -> None:
    place = roof(name, region, overhang=overhang)

    assert place.written.min.x == region.min.x - overhang
    assert place.written.max.x == region.max.x + overhang
    assert place.written.min.z == region.min.z - overhang
    assert place.written.max.z == region.max.z + overhang


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_a_roof_tops_out_where_its_familys_course_table_says(
    name: str, region: Region, pitch: int, overhang: int
) -> None:
    place = roof(name, region, pitch=pitch, overhang=overhang)

    assert place.written.max.y == predicted_top(name, region, pitch, overhang)


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
def test_finalize_settles_every_roof_and_gives_every_stair_a_shape(
    name: str, region: Region, pitch: int
) -> None:
    place = roof(name, region, pitch=pitch)

    settled = finalize(place.grid)

    for cell in stairs_at(place.grid):
        assert settled.get_block(*cell).get("shape") is not None


@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
def test_a_gable_with_ends_leaves_no_hole_under_its_triangles(region: Region, pitch: int) -> None:
    bare = roof(GABLE, region, pitch=pitch)
    filled = roof(GABLE, region, pitch=pitch, ends=WALL)

    base = region.max.y + 1
    skin = tops(bare.grid)
    for column in end_columns(region):
        for y in range(base, skin[column]):
            assert Cell(column[0], y, column[1]) in filled.grid
    assert len(filled.grid) > len(bare.grid)


@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
def test_a_gable_without_ends_touches_nothing_under_its_skin(region: Region, pitch: int) -> None:
    place = roof(GABLE, region, pitch=pitch)

    for column, heights in columns(place.grid).items():
        assert len(heights) <= pitch
        assert heights[0] >= place.written.min.y
        assert Cell(column[0], place.written.min.y - 1, column[1]) not in place.grid


@pytest.mark.parametrize("pitch", PITCHES)
def test_a_hip_over_a_square_footprint_reads_the_same_from_every_side(pitch: int) -> None:
    """A quarter turn moves its cells onto themselves, and a reflection carries every facing to
    the facing the mirror would give it. Which of the two shapes a corner takes is vanilla's
    call, not ours, so nothing here looks at `shape`."""
    place = roof(HIP, SQUARE, pitch=pitch)

    low, high = place.written.min, place.written.max
    written = {cell for cell, _ in place.grid.blocks()}
    turned = {Cell(low.x + (cell.z - low.z), cell.y, low.z + (high.x - cell.x)) for cell in written}
    assert turned == written
    assert mirrored(place.grid, place.written, "x") == states(place.grid)
    assert mirrored(place.grid, place.written, "z") == states(place.grid)


def mirrored(grid: Grid, extent: Region, axis: str) -> dict[Cell, str]:
    """The roof reflected across its own middle, with every facing reflected with it."""
    swap = {"east": "west", "west": "east"} if axis == "x" else {"north": "south", "south": "north"}
    result: dict[Cell, str] = {}
    for cell, state in grid.blocks():
        facing = state.get("facing")
        turned = state if facing is None else state.with_properties(facing=swap.get(facing, facing))
        moved = (
            Cell(extent.min.x + extent.max.x - cell.x, cell.y, cell.z)
            if axis == "x"
            else Cell(cell.x, cell.y, extent.min.z + extent.max.z - cell.z)
        )
        result[moved] = str(turned)
    return result


@pytest.mark.parametrize("pitch", PITCHES)
def test_a_hips_four_eave_corners_finalize_to_outer_shapes(pitch: int) -> None:
    """A hip corner is two facings meeting, and vanilla's rule turns the pair into an outer
    shape. Nothing in the primitive computes it; the T2 paste case is what proves it right."""
    place = roof(HIP, SQUARE, pitch=pitch)

    settled = finalize(place.grid)

    low, high = place.written.min, place.written.max
    eave = low.y + pitch - 1
    for x in (low.x, high.x):
        for z in (low.z, high.z):
            assert settled.get_block(x, eave, z).get("shape") in ("outer_left", "outer_right")


@pytest.mark.parametrize(
    ("region", "expected"),
    [(LONG, {"north", "south"}), (SQUARE, {"north", "south"}), (DEEP, {"east", "west"})],
)
def test_a_gable_without_a_ridge_runs_it_along_the_longer_wall(
    region: Region, expected: set[str]
) -> None:
    place = roof(GABLE, region)

    assert facings(place.grid) == expected


@pytest.mark.parametrize(
    ("ridge", "expected"),
    [(Ridge.EAST_WEST, {"north", "south"}), (Ridge.NORTH_SOUTH, {"east", "west"})],
)
def test_a_gable_given_a_ridge_uses_it_whatever_the_footprint_is(
    ridge: Ridge, expected: set[str]
) -> None:
    place = roof(GABLE, LONG, ridge=ridge)

    assert facings(place.grid) == expected


@pytest.mark.parametrize("fall", list(api.HORIZONTAL))
def test_a_shed_falls_the_way_it_was_told_and_its_stairs_point_back_up(fall: Direction) -> None:
    place = roof(SHED, SQUARE, fall=fall)

    assert facings(place.grid) == {str(fall.opposite)}


@pytest.mark.parametrize("name", PITCHED)
def test_a_pitch_below_one_is_refused_naming_the_value(name: str) -> None:
    with pytest.raises(BadRoof) as caught:
        roof(name, SQUARE, pitch=0)

    assert "0" in str(caught.value)


@pytest.mark.parametrize("name", FAMILIES)
def test_an_overhang_below_nought_is_refused_naming_the_value(name: str) -> None:
    with pytest.raises(BadRoof) as caught:
        roof(name, SQUARE, overhang=-1)

    assert "-1" in str(caught.value)


@pytest.mark.parametrize("fall", [Direction.UP, Direction.DOWN])
def test_a_shed_falling_up_or_down_is_refused_naming_the_direction(fall: Direction) -> None:
    with pytest.raises(BadRoof) as caught:
        roof(SHED, SQUARE, fall=fall)

    assert str(fall) in str(caught.value)


SLIVER: Final = Region.sized((0, 0, 0), width=1, height=3, length=9)


@pytest.mark.parametrize(
    ("name", "fall"),
    [(GABLE, Direction.SOUTH), (HIP, Direction.SOUTH), (SHED, Direction.EAST)],
)
def test_a_footprint_one_cell_across_the_slope_is_refused_naming_the_size(
    name: str, fall: Direction
) -> None:
    with pytest.raises(BadRoof) as caught:
        roof(name, SLIVER, overhang=0, fall=fall)

    assert "(1, 3, 9)" in str(caught.value)


@pytest.mark.parametrize("name", FAMILIES)
def test_every_cell_a_roof_writes_carries_the_roofs_own_name(name: str) -> None:
    place = roof(name, SQUARE)

    assert {event.label for event in place.grid.events} == {name}


def test_a_gables_end_walls_are_labelled_by_the_roof_that_wrote_them() -> None:
    place = roof(GABLE, SQUARE, ends=WALL)

    assert {event.label for event in place.grid.events} == {"gable_roof"}


@pytest.mark.parametrize("name", FAMILIES)
def test_the_same_seed_gives_the_same_cells_and_states(name: str) -> None:
    weathered = MaterialSet.of(
        ["oak_stairs", "spruce_stairs"], secondary=["oak_planks", "spruce_planks"]
    )

    def run(seed: int) -> dict[Cell, str]:
        return states(roof(name, SQUARE, materials=weathered, seed=seed).grid)

    assert run(3) == run(3)
    assert run(3) != run(4)


def test_every_roof_is_exported_from_the_api_under_its_own_name() -> None:
    for name in FAMILIES:
        assert name in api.__all__
        assert getattr(api, name).__name__ == name
        assert api.entry(name).kind is api.Kind.PRIMITIVE
    assert {"Ridge", "BadRoof"} <= set(api.__all__)


SHEET: Final = Path("fixtures/roofs.py")
SHEET_SEED: Final = 1


def test_the_roof_sheet_loads_at_version_one_and_builds() -> None:
    loaded = load_blueprint(SHEET)

    grid = run_blueprint(loaded, SHEET_SEED)

    assert callable(loaded.build)
    assert len(grid) > 0


def test_the_roof_sheets_four_roofs_stand_clear_of_one_another() -> None:
    """What makes the sheet legible: one roof to a subject, and no subject touching its
    neighbour. Read off the labels, which is the attribution seam the decorator carved."""
    grid = finalize(run_blueprint(load_blueprint(SHEET), SHEET_SEED))
    spans: dict[str, tuple[int, int]] = {}
    for event in grid.events:
        if event.label in FAMILIES:
            low, high = spans.get(event.label, (event.x, event.x))
            spans[event.label] = (min(low, event.x), max(high, event.x))

    assert set(spans) == set(FAMILIES)
    ordered = sorted(spans.values())
    for first, second in pairwise(ordered):
        assert first[1] < second[0]


ROOF_FOOTPRINT: Final = Region.sized((0, 0, 0), width=7, height=1, length=9)

T1_CORNERS: Final[Mapping[str, Cell]] = {
    GABLE: Cell(2024, GROUND_Y, 1000),
    HIP: Cell(2152, GROUND_Y, 1000),
    SHED: Cell(2280, GROUND_Y, 1000),
    FLAT: Cell(2408, GROUND_Y, 1000),
}
T2_CORNERS: Final[Mapping[str, Cell]] = {
    GABLE: Cell(2088, GROUND_Y, 1000),
    HIP: Cell(2216, GROUND_Y, 1000),
    SHED: Cell(2344, GROUND_Y, 1000),
}
"""Flat gets T1 only: a slab of full blocks carries no finalizer-owned property for T2 to
compute, so placing it would prove nothing the T1 case has not already (DP18)."""


def bare_roof(name: str) -> Grid:
    """The roof alone over a 7 by 9 footprint. No wall under it: the stair shape rule reads only
    cells at the same height and the same half, so a house would lengthen the case by one
    `/setblock` per wall cell and change nothing it computes (DP18)."""
    return roof(name, ROOF_FOOTPRINT).grid


@pytest.mark.paste
@pytest.mark.parametrize("name", list(T1_CORNERS))
def test_t1_a_pasted_roof_reads_back_as_written(paste_session: PasteSession, name: str) -> None:
    settled = finalize(bare_roof(name))
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, T1_CORNERS[name], f"roof-{name}")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
@pytest.mark.parametrize("name", list(T2_CORNERS))
def test_t2_the_game_shapes_a_placed_roof_as_the_finalizer_does(
    paste_session: PasteSession, name: str
) -> None:
    """The hip is the case that matters: the one place in the repo where the game is asked
    whether our corners are its corners."""
    grid = bare_roof(name)

    read = paste_session.place(grid, T2_CORNERS[name], f"roof-{name}-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


def planned(
    name: str,
    region: Region,
    *,
    pitch: int = 1,
    overhang: int = 1,
    ridge: Ridge | None = None,
    fall: Direction = Direction.SOUTH,
) -> RoofPlan:
    """The same call shape as `roof`, less the context and the materials: one loop for both."""
    if name == GABLE:
        return RoofPlan.gable(region, pitch=pitch, overhang=overhang, ridge=ridge)
    if name == HIP:
        return RoofPlan.hip(region, pitch=pitch, overhang=overhang)
    if name == SHED:
        return RoofPlan.shed(region, fall=fall, pitch=pitch, overhang=overhang)
    return RoofPlan.flat(region, overhang=overhang)


@pytest.mark.parametrize("name", FAMILIES)
@pytest.mark.parametrize("region", SPREAD)
@pytest.mark.parametrize("pitch", PITCHES)
@pytest.mark.parametrize("overhang", OVERHANGS)
def test_a_plan_says_what_the_build_did_column_by_column(
    name: str, region: Region, pitch: int, overhang: int
) -> None:
    """Held against the grid and never against itself. The plan and the build share one
    arithmetic, so comparing them to each other would prove nothing; comparing the plan to the
    cells catches a change in the write, in the extent or in the ends fill."""
    place = roof(name, region, pitch=pitch, overhang=overhang)
    plan = planned(name, region, pitch=pitch, overhang=overhang)
    built = tops(place.grid)

    columns = {
        (x, z)
        for x in range(plan.region.min.x, plan.region.max.x + 1)
        for z in range(plan.region.min.z, plan.region.max.z + 1)
    }
    assert {column: plan.skin_y(*column) for column in columns} == built
    assert plan.eave_y == min(built.values())
    assert plan.ridge_y == max(built.values())
    assert plan.region == place.written


@pytest.mark.parametrize("name", FAMILIES)
def test_a_plan_reaches_no_further_than_the_roof_does(name: str) -> None:
    outside = (SQUARE.min.x - 5, SQUARE.min.z - 5)

    assert planned(name, SQUARE).skin_y(*outside) is None


REFUSALS: tuple[tuple[str, dict[str, object], Region], ...] = (
    (GABLE, {"pitch": 0}, SQUARE),
    (HIP, {"pitch": 0}, SQUARE),
    (SHED, {"pitch": 0}, SQUARE),
    (GABLE, {"overhang": -1}, SQUARE),
    (HIP, {"overhang": -1}, SQUARE),
    (SHED, {"overhang": -1}, SQUARE),
    (FLAT, {"overhang": -1}, SQUARE),
    (SHED, {"fall": Direction.UP}, SQUARE),
    (GABLE, {"overhang": 0}, SLIVER),
    (HIP, {"overhang": 0}, SLIVER),
    (SHED, {"overhang": 0, "fall": Direction.EAST}, SLIVER),
)
"""One row per guard a roof has, so an author who asks the plan first is refused what an author
who builds first is refused, in the same words."""


@pytest.mark.parametrize(
    ("name", "given", "region"), REFUSALS, ids=[f"{row[0]}-{row[1]}" for row in REFUSALS]
)
def test_a_plan_refuses_exactly_what_the_build_refuses_and_says_the_same_thing(
    name: str, given: dict[str, object], region: Region
) -> None:
    with pytest.raises(BadRoof) as built:
        roof(name, region, **given)  # pyright: ignore[reportArgumentType]
    with pytest.raises(BadRoof) as asked:
        planned(name, region, **given)  # pyright: ignore[reportArgumentType]

    assert str(asked.value) == str(built.value)


def test_the_plan_is_exported_and_builds_nothing() -> None:
    assert "RoofPlan" in api.__all__
    assert api.RoofPlan is RoofPlan
    assert not any(found.name == "RoofPlan" for found in api.catalog())
