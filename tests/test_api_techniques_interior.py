"""What the interior techniques guarantee: the stairwell's well, rail and lint reading, the
hearth's composition with a chimney, the clusters' cells and states, and the lamps' mounts.

No property-testing library is installed, so each property is a loop over a hand-built spread.
The geometry a technique hides is written out again here, per facing, with explicit arithmetic
and never through the technique's own helpers, so the table is held against an independent
reading of the same idea. The equivalence cases import the early cottage's longhand from
`fixtures/cottage_early.py` and hold it against the technique on the same cells.

The three tests that carry the step's claims are the lint ones: a stairwell leaves lint with no
floor gap and no unreachable storey where a bare flight leaves one, and a light rhythm silences
the unlit check on a shell that fired it.

The `paste`-marked pairs at the bottom are where the game is asked two things no earlier case has
pasted: whether fence posts around an open well beside a flight connect as the finalizer says,
and whether a furnished room, a bed pair, a carpet, fence legs under a slab, stair seats and
lanterns under a lid, survives being placed.
"""

import random
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.interior import BadRun, stair_run, supported
from baumeister.api.massing import box, floor, hollow_box
from baumeister.api.materials import MaterialSet, Role
from baumeister.api.openings import door, offsets
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.roofs import gable_roof
from baumeister.api.techniques.interior import (
    BadFurnishing,
    Cluster,
    furnish,
    hearth,
    light_rhythm,
    stairwell,
)
from baumeister.api.techniques.roof import chimney
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.drop import DATA_VERSION
from baumeister.finalize import finalize
from baumeister.grid import AIR, Cell, Grid
from baumeister.lint import CheckName, lint_build
from baumeister.registry import ShapeFamily, default_registry
from baumeister.rooms import derive_rooms
from baumeister.schematic import Size, relative_cells
from fixtures import cottage_early, techniques
from fixtures.paste import GROUND_Y, PasteSession, mismatches

SEED: Final = 1
WALL: Final = "cobblestone"
DECK_BOARDS: Final = "oak_planks"
LID: Final = Region.sized((0, 0, 0), width=13, height=5, length=7)
"""The sheet's box: three interior courses, its lid standing in for an upper floor."""
TWO_STOREY: Final = Region.sized((0, 0, 0), width=13, height=10, length=7)
DECK_Y: Final = 5
DECK: Final = Region.corners((1, DECK_Y, 1), (11, DECK_Y, 5))
DOOR: Final = (6, 1, 6)
NEGATIVE: Final = Region.corners((-20, -9, -30), (-8, -5, -24))
FLIGHT: Final = MaterialSet.of("spruce_stairs", secondary="spruce_planks")
OPEN_FLIGHT: Final = "spruce_stairs"
RAIL: Final = "spruce_fence"
LOW_WALL: Final = "cobblestone_wall"
STEP: Final = {
    Direction.EAST: (1, 0),
    Direction.WEST: (-1, 0),
    Direction.SOUTH: (0, 1),
    Direction.NORTH: (0, -1),
}


class Built(NamedTuple):
    grid: Grid
    b: BuildContext
    prepared: int


def context(grid: Grid, seed: int = SEED) -> BuildContext:
    return BuildContext(grid, random.Random(seed), default_registry())


def lidded(shell: Region = LID, seed: int = SEED) -> Built:
    grid = Grid()
    b = context(grid, seed)
    hollow_box(b, shell, WALL)
    return Built(grid, b, len(grid.events))


def storeyed(seed: int = SEED) -> Built:
    """A two-storey shell: ten courses of wall, a plank deck at course five over the interior,
    a door on the ground floor so its room is not sealed."""
    grid = Grid()
    b = context(grid, seed)
    hollow_box(b, TWO_STOREY, WALL)
    floor(b, DECK, DECK_BOARDS)
    door(b, DOOR, Direction.SOUTH)
    return Built(grid, b, len(grid.events))


def written(place: Built) -> dict[Cell, BlockState]:
    return {
        Cell(event.x, event.y, event.z): place.grid.get_block(event.x, event.y, event.z)
        for event in place.grid.events[place.prepared :]
    }


def is_air(grid: Grid, cell: Cell) -> bool:
    return grid.get_block(*cell).name == AIR.name


# ------------------------------------------------------------------- stairwell ---


class Flight(NamedTuple):
    shell: str
    region: Region
    facing: Direction
    headroom: int = 2
    railing: str | None = RAIL


def flight_under_lid(facing: Direction, height: int, shell: Region = LID) -> Region:
    """A flight of `height` treads ending in the shell's lid, one row in from the north and west
    walls, running along the facing's axis."""
    top = shell.max.y
    low = Cell(shell.min.x + 2, top - height + 1, shell.min.z + 2)
    if facing in (Direction.EAST, Direction.WEST):
        return Region.corners(low, Cell(low.x + height - 1, top, low.z))
    return Region.corners(low, Cell(low.x, top, low.z + height - 1))


FLIGHTS: Final = (
    *(Flight("lid", flight_under_lid(facing, 4), facing) for facing in HORIZONTAL),
    Flight("lid", flight_under_lid(Direction.EAST, 2), Direction.EAST),
    Flight("lid", flight_under_lid(Direction.SOUTH, 4), Direction.SOUTH, headroom=1),
    Flight("lid", flight_under_lid(Direction.WEST, 4), Direction.WEST, railing=None),
    Flight("lid", flight_under_lid(Direction.NORTH, 4), Direction.NORTH, railing=LOW_WALL),
    Flight("deck", Region.corners((2, 1, 2), (6, DECK_Y, 2)), Direction.EAST),
    Flight("deck", Region.corners((3, 1, 1), (3, DECK_Y, 5)), Direction.NORTH, headroom=1),
    Flight("deck", Region.corners((4, 1, 3), (8, DECK_Y, 3)), Direction.WEST),
    Flight("lid", flight_under_lid(Direction.EAST, 4, NEGATIVE), Direction.EAST),
)
"""The four facings under a lid, heights two and four, headroom one and two, no rail and a wall
for a rail, three flights of five under a deck, and one below the origin."""


def built_for(flight: Flight, seed: int = SEED) -> Built:
    if flight.shell == "deck":
        return storeyed(seed)
    shell = NEGATIVE if flight.region.min in NEGATIVE else LID
    return lidded(shell, seed)


def treads_of(region: Region, facing: Direction) -> dict[int, frozenset[Cell]]:
    """The tread cells per step, written out per facing: the flight climbs one cell along the
    direction of travel per course, across the whole of the other axis."""
    found: dict[int, frozenset[Cell]] = {}
    for step in range(region.height):
        y = region.min.y + step
        if facing is Direction.EAST:
            cells = {Cell(region.min.x + step, y, z) for z in range(region.min.z, region.max.z + 1)}
        elif facing is Direction.WEST:
            cells = {Cell(region.max.x - step, y, z) for z in range(region.min.z, region.max.z + 1)}
        elif facing is Direction.SOUTH:
            cells = {Cell(x, y, region.min.z + step) for x in range(region.min.x, region.max.x + 1)}
        else:
            cells = {Cell(x, y, region.max.z - step) for x in range(region.min.x, region.max.x + 1)}
        found[step] = frozenset(cells)
    return found


def flight_cells(region: Region, facing: Direction) -> frozenset[Cell]:
    """The flight proper: every tread and every cell under a tread down to the region's bottom
    course, which is what `stair_run` writes. The top course beside the top tread is floor."""
    return frozenset(
        Cell(cell.x, y, cell.z)
        for cells in treads_of(region, facing).values()
        for cell in cells
        for y in range(region.min.y, cell.y + 1)
    )


def well_of(region: Region, facing: Direction, headroom: int) -> frozenset[Cell]:
    top = region.max.y
    return frozenset(
        Cell(cell.x, top, cell.z)
        for step, cells in treads_of(region, facing).items()
        for cell in cells
        if top - headroom <= region.min.y + step <= top - 1
    )


def posts_of(before: Grid, flight: Flight) -> frozenset[Cell]:
    """Where the rail stands, from the grid as it was before the technique: one course over
    every placed floor cell four-adjacent to the well or the top tread, less those cells and the
    landing, where the cell over it was air."""
    region, facing = flight.region, flight.facing
    top = region.max.y
    well = well_of(region, facing, flight.headroom)
    top_tread = treads_of(region, facing)[region.height - 1]
    dx, dz = STEP[facing]
    landing = {Cell(cell.x + dx, top, cell.z + dz) for cell in top_tread}
    edge = well | top_tread
    around = {
        Cell(cell.x + sx, top, cell.z + sz)
        for cell in edge
        for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1))
    }
    return frozenset(
        Cell(cell.x, top + 1, cell.z)
        for cell in around - edge - landing
        if not is_air(before, cell) and is_air(before, Cell(cell.x, top + 1, cell.z))
    )


def apply(place: Built, flight: Flight) -> Region:
    return stairwell(
        place.b,
        flight.region,
        FLIGHT,
        facing=flight.facing,
        railing=flight.railing,
        headroom=flight.headroom,
    )


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda flight: f"{flight.shell}-{flight.facing}")
def test_the_flight_is_stair_runs_and_nothing_of_it_differs(flight: Flight) -> None:
    theirs = built_for(flight)
    ours = built_for(flight)

    stair_run(theirs.b, flight.region, FLIGHT, facing=flight.facing)
    apply(ours, flight)

    for cell in flight_cells(flight.region, flight.facing):
        assert ours.grid.get_block(*cell) == theirs.grid.get_block(*cell), cell
    for cells in treads_of(flight.region, flight.facing).values():
        for cell in cells:
            state = ours.grid.get_block(*cell)
            assert default_registry().family(state.name) is ShapeFamily.STAIRS
            assert state.get("facing") == str(flight.facing)


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda flight: f"{flight.shell}-{flight.facing}")
def test_the_well_is_exactly_the_floor_over_the_treads_within_headroom(flight: Flight) -> None:
    place = built_for(flight)
    top = flight.region.max.y
    floor_before = {
        cell: place.grid.get_block(*cell)
        for cell, _ in place.grid.blocks()
        if cell.y == top and cell not in flight.region
    }
    well = well_of(flight.region, flight.facing, flight.headroom)

    apply(place, flight)

    assert well
    assert all(is_air(place.grid, cell) for cell in well)
    for cell, state in floor_before.items():
        assert place.grid.get_block(*cell) == state, cell
    cut = {cell for cell, state in written(place).items() if state.name == AIR.name}
    assert cut == well


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda flight: f"{flight.shell}-{flight.facing}")
def test_the_top_tread_stands_in_the_floor_course(flight: Flight) -> None:
    place = built_for(flight)

    apply(place, flight)

    for cell in treads_of(flight.region, flight.facing)[flight.region.height - 1]:
        assert cell.y == flight.region.max.y
        state = place.grid.get_block(*cell)
        assert default_registry().family(state.name) is ShapeFamily.STAIRS


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda flight: f"{flight.shell}-{flight.facing}")
def test_posts_stand_on_exactly_the_floor_around_the_well_and_the_top_tread(
    flight: Flight,
) -> None:
    place = built_for(flight)
    expected = posts_of(place.grid, flight)

    returned = apply(place, flight)

    posts = {
        cell: state for cell, state in written(place).items() if cell.y == flight.region.max.y + 1
    }
    if flight.railing is None:
        assert posts == {}
    else:
        assert set(posts) == expected
        assert {state.name for state in posts.values()} == {f"minecraft:{flight.railing}"}
        assert all(cell in returned for cell in posts)
    assert returned == Region.corners(
        (flight.region.min.x - 1, flight.region.min.y, flight.region.min.z - 1),
        (flight.region.max.x + 1, flight.region.max.y + 1, flight.region.max.z + 1),
    )


def test_the_landing_is_left_open_and_the_rail_closes_the_other_three_sides() -> None:
    """The sheet's flight: four treads east under the lid, one row in from the north wall."""
    flight = FLIGHTS[1]
    assert flight.facing is Direction.EAST
    place = built_for(flight)

    apply(place, flight)

    top = flight.region.max.y
    z = flight.region.min.z
    posts = {cell for cell in written(place) if cell.y == top + 1}
    assert Cell(flight.region.max.x + 1, top + 1, z) not in posts
    assert posts == {
        Cell(flight.region.min.x, top + 1, z),
        *(Cell(x, top + 1, z - 1) for x in range(flight.region.min.x + 1, flight.region.max.x + 1)),
        *(Cell(x, top + 1, z + 1) for x in range(flight.region.min.x + 1, flight.region.max.x + 1)),
    }


def test_a_wall_that_continues_above_the_floor_gets_no_post_on_it() -> None:
    """A flight against the north wall of the two-storey shell: the wall cell beside the well
    is placed and the cell over it is wall, so no post stands there."""
    place = storeyed()
    flight = Flight("deck", Region.corners((2, 1, 1), (6, DECK_Y, 1)), Direction.EAST)

    apply(place, flight)

    posts = {cell for cell in written(place) if cell.y == DECK_Y + 1}
    assert all(cell.z != 0 for cell in posts)
    assert posts == {Cell(x, DECK_Y + 1, 2) for x in range(4, 7)} | {Cell(3, DECK_Y + 1, 1)}


def test_a_stairwells_well_carries_the_techniques_name_and_the_rest_their_primitives() -> None:
    place = storeyed()

    apply(place, FLIGHTS[-4])

    labels = {event.label for event in place.grid.events[place.prepared :]}
    assert labels == {"stair_run", "stairwell", "place"}
    carved = {
        Cell(event.x, event.y, event.z)
        for event in place.grid.events[place.prepared :]
        if event.label == "stairwell"
    }
    assert carved and all(is_air(place.grid, cell) for cell in carved)


def test_a_stairwell_leaves_lint_reading_two_storeys_reached_where_a_bare_flight_does_not() -> None:
    """The claim the technique exists for: floor gaps nought, unreachable storeys nought, sealed
    rooms nought and two storeys after a stairwell, where the same flight through `stair_run`
    leaves the upper storey unreachable."""
    bare = storeyed()
    welled = storeyed()
    flight = FLIGHTS[-4]

    stair_run(bare.b, flight.region, FLIGHT, facing=flight.facing)
    apply(welled, flight)

    before = lint_build(finalize(bare.grid), events=bare.grid.events)
    after = lint_build(finalize(welled.grid), events=welled.grid.events)
    assert before.check(CheckName.UNREACHABLE_LEVELS).count == 1
    assert after.check(CheckName.FLOOR_GAPS).count == 0
    assert after.check(CheckName.UNREACHABLE_LEVELS).count == 0
    assert after.check(CheckName.SEALED_ROOMS).count == 0
    assert len(derive_rooms(finalize(welled.grid)).storeys) == 2
    assert after.raw is not None and after.raw.raw == 0


def test_a_flight_with_no_floor_over_it_is_refused_naming_the_course() -> None:
    place = storeyed()
    flight = Region.corners((2, 1, 2), (4, 3, 2))

    with pytest.raises(BadRun) as caught:
        stairwell(place.b, flight, FLIGHT, facing=Direction.EAST)

    assert "no floor at course 3" in str(caught.value)
    assert written(place) == {}


@pytest.mark.parametrize(
    ("region", "headroom", "named"),
    [
        (Region.corners((2, 4, 2), (2, 4, 2)), 2, "a step"),
        (flight_under_lid(Direction.EAST, 4), 0, "headroom"),
        (Region.corners((2, 1, 2), (4, 4, 2)), 2, "climbs"),
    ],
)
def test_a_flight_that_is_not_a_stairwell_is_refused_naming_the_thing(
    region: Region, headroom: int, named: str
) -> None:
    place = lidded()

    with pytest.raises(BadRun) as caught:
        stairwell(place.b, region, FLIGHT, facing=Direction.EAST, headroom=headroom)

    assert named in str(caught.value)
    assert written(place) == {}


def test_a_stairwell_at_negative_coordinates_lands_where_the_table_says() -> None:
    flight = FLIGHTS[-1]
    place = built_for(flight)
    expected = posts_of(place.grid, flight)

    apply(place, flight)

    assert well_of(flight.region, flight.facing, flight.headroom) <= set(written(place))
    assert {cell for cell in written(place) if cell.y == flight.region.max.y + 1} == expected


def test_the_technique_hides_the_early_cottage_authors_flight_well_and_rail() -> None:
    """The author laid the loft deck as two `floor` calls with a gap over the whole flight, ran
    `stair_run`, and railed the gap's west edge with five `place` calls. The technique over the
    same flight, on a deck laid whole, writes the same treads, opens its well inside the gap the
    author left, and stands the posts beside the well where the author stood them; it also rails
    the top tread and the well's far end, which the author did not, and leaves the rest of the
    author's gap as floor."""
    theirs = Grid()
    ours = Grid()
    author = context(theirs)
    us = context(ours)
    for b in (author, us):
        api.walls(b, cottage_early.SHELL, WALL)
    cottage_early.frame_and_floors(author)
    prepared = len(ours.events)
    floor(
        us, Region.corners((1, cottage_early.LOFT, 1), (11, cottage_early.LOFT, 7)), "spruce_planks"
    )
    region = Region.corners((11, cottage_early.SILL, 2), (11, cottage_early.LOFT, 6))
    stairwell(us, region, cottage_early.FLIGHT, facing=Direction.NORTH, railing="spruce_fence")

    authors_gap = {
        Cell(11, cottage_early.LOFT, z)
        for z in range(1, 8)
        if is_air(theirs, Cell(11, cottage_early.LOFT, z))
    }
    authors_posts = {
        Cell(event.x, event.y, event.z)
        for event in theirs.events
        if theirs.get_block(event.x, event.y, event.z).name == "minecraft:spruce_fence"
    }
    well = {
        Cell(event.x, event.y, event.z)
        for event in ours.events[prepared:]
        if ours.get_block(event.x, event.y, event.z).name == AIR.name
    }
    posts = {
        Cell(event.x, event.y, event.z)
        for event in ours.events[prepared:]
        if ours.get_block(event.x, event.y, event.z).name == "minecraft:spruce_fence"
    }
    for cell in flight_cells(region, Direction.NORTH):
        assert ours.get_block(*cell) == theirs.get_block(*cell), cell
    assert well and well < authors_gap
    beside_well = {Cell(10, cottage_early.EAVES, cell.z) for cell in well}
    assert posts & authors_posts == beside_well
    assert posts - authors_posts == {
        Cell(10, cottage_early.EAVES, 2),
        Cell(11, cottage_early.EAVES, max(cell.z for cell in well) + 1),
    }


# --------------------------------------------------------------- light_rhythm ---

ROOM: Final = LID.inset(1)
HANGING: Final = "lantern[hanging=true]"
STANDING: Final = "lantern"
TORCH: Final = "wall_torch"


class Rhythm(NamedTuple):
    block: str
    pitch: int = 4
    margin: int = 1


RHYTHMS: Final = (
    Rhythm(HANGING),
    Rhythm(STANDING),
    Rhythm("torch"),
    Rhythm("soul_lantern[hanging=true]"),
    Rhythm(HANGING, pitch=3),
    Rhythm(HANGING, pitch=5),
    Rhythm(HANGING, margin=0),
    Rhythm(STANDING, pitch=3, margin=0),
)


def grid_positions(region: Region, rhythm: Rhythm, y: int) -> list[Cell]:
    columns = offsets(region.width, 1, rhythm.pitch - 1, rhythm.margin)
    rows = offsets(region.length, 1, rhythm.pitch - 1, rhythm.margin)
    return [
        Cell(region.min.x + column, y, region.min.z + row) for row in rows for column in columns
    ]


def hangs(block: str) -> bool:
    return "hanging=true" in block


@pytest.mark.parametrize("rhythm", RHYTHMS, ids=lambda rhythm: f"{rhythm.block}-{rhythm.pitch}")
def test_lamps_stand_at_the_offsets_positions_on_the_course_their_mount_names(
    rhythm: Rhythm,
) -> None:
    place = lidded()
    y = ROOM.max.y if hangs(rhythm.block) else ROOM.min.y
    expected = grid_positions(ROOM, rhythm, y)

    returned = light_rhythm(place.b, ROOM, rhythm.block, pitch=rhythm.pitch, margin=rhythm.margin)

    assert expected
    assert list(written(place)) == expected
    assert [region.min for region in returned] == expected
    assert all(region.min == region.max for region in returned)
    for cell, state in written(place).items():
        assert supported(place.b, cell, state)
        assert str(state) == f"minecraft:{rhythm.block}"


def test_wall_torches_sit_on_all_four_walls_at_the_top_course_facing_away_from_them() -> None:
    place = lidded()
    top = ROOM.max.y
    along_x = [ROOM.min.x + offset for offset in offsets(ROOM.width, 1, 3, 1)]
    along_z = [ROOM.min.z + offset for offset in offsets(ROOM.length, 1, 3, 1)]
    expected = {
        **{Cell(x, top, ROOM.min.z): Direction.SOUTH for x in along_x},
        **{Cell(ROOM.max.x, top, z): Direction.WEST for z in along_z},
        **{Cell(x, top, ROOM.max.z): Direction.NORTH for x in along_x},
        **{Cell(ROOM.min.x, top, z): Direction.EAST for z in along_z},
    }

    light_rhythm(place.b, ROOM, TORCH)

    lit = written(place)
    assert set(lit) == set(expected)
    for cell, state in lit.items():
        assert state.get("facing") == str(expected[cell]), cell
        assert supported(place.b, cell, state)


def test_a_corner_is_left_to_neither_wall_at_margin_nought() -> None:
    place = lidded()

    light_rhythm(place.b, ROOM, TORCH, pitch=2, margin=0)

    corners = {(x, z) for x in (ROOM.min.x, ROOM.max.x) for z in (ROOM.min.z, ROOM.max.z)}
    assert all((cell.x, cell.z) not in corners for cell in written(place))
    assert written(place)


def test_a_position_with_no_support_is_skipped_and_the_rest_are_lit() -> None:
    """A hole in the lid over the first column: that lantern has nothing to hang from."""
    place = lidded()
    expected = grid_positions(ROOM, Rhythm(HANGING), ROOM.max.y)
    hole = Cell(expected[0].x, LID.max.y, expected[0].z)
    box(place.b, Region(min=hole, max=hole), "air")
    prepared = len(place.grid.events)

    returned = light_rhythm(place.b, ROOM, HANGING)

    lit = [Cell(event.x, event.y, event.z) for event in place.grid.events[prepared:]]
    assert lit == expected[1:]
    assert [region.min for region in returned] == expected[1:]


def test_the_unlit_check_fires_on_the_plain_shell_and_falls_silent_after_a_rhythm() -> None:
    dark = lidded()
    lit = lidded()
    for place in (dark, lit):
        door(place.b, DOOR, Direction.SOUTH)
    light_rhythm(lit.b, ROOM, HANGING)

    before = lint_build(finalize(dark.grid), events=dark.grid.events)
    after = lint_build(finalize(lit.grid), events=lit.grid.events)

    assert before.check(CheckName.UNLIT_ROOMS).count == 1
    assert after.check(CheckName.UNLIT_ROOMS).count == 0
    assert after.raw is not None and after.raw.raw == 0


@pytest.mark.parametrize(
    ("block", "pitch", "named"),
    [
        ("sea_lantern", 4, "needs nothing"),
        ("red_carpet", 4, "lies on anything"),
        (HANGING, 1, "pitch"),
    ],
)
def test_a_block_or_a_pitch_that_is_not_a_rhythm_is_refused_naming_the_thing(
    block: str, pitch: int, named: str
) -> None:
    place = lidded()

    with pytest.raises(BadFurnishing) as caught:
        light_rhythm(place.b, ROOM, block, pitch=pitch)

    assert named in str(caught.value)
    assert written(place) == {}


def test_a_margin_below_nought_is_refused_naming_it() -> None:
    place = lidded()

    with pytest.raises(BadFurnishing) as caught:
        light_rhythm(place.b, ROOM, HANGING, margin=-1)

    assert "-1" in str(caught.value)


def test_a_rhythm_that_lights_nothing_is_refused_naming_the_block_and_the_region() -> None:
    place = lidded()
    open_air = ROOM.moved(y=LID.height + 2)

    with pytest.raises(BadFurnishing) as caught:
        light_rhythm(place.b, open_air, HANGING)

    assert "lantern" in str(caught.value)
    assert str(open_air.size) in str(caught.value)
    assert written(place) == {}


def test_a_rhythm_at_negative_coordinates_lands_where_the_table_says() -> None:
    place = lidded(NEGATIVE)
    room = NEGATIVE.inset(1)

    light_rhythm(place.b, room, HANGING)

    assert list(written(place)) == grid_positions(room, Rhythm(HANGING), room.max.y)


def test_every_lamp_goes_through_light() -> None:
    place = lidded()

    light_rhythm(place.b, ROOM, HANGING)

    assert {event.label for event in place.grid.events[place.prepared :]} == {"light"}


# ---------------------------------------------------------------------- hearth ---

SURROUND: Final = MaterialSet.of("dark_oak_log", secondary="smooth_sandstone", trim="dark_oak_slab")
BARE_SURROUND: Final = MaterialSet.of("dark_oak_log", secondary="smooth_sandstone")
STACK: Final = MaterialSet.of(
    "bricks", secondary="mossy_stone_bricks", trim="smooth_stone_slab", accent="brick_wall"
)
WEST_STACK: Final = Region.corners((-2, 0, 1), (0, 12, 5))
HEARTH_FACE: Final = Region.corners((0, 1, 1), (0, 2, 5))
CAMPFIRE: Final = "campfire"


class Fireplace(NamedTuple):
    face: Region
    outward: Direction
    bump: Region
    """The solid stack the face is the room side of, written before the hearth."""
    materials: MaterialSet = SURROUND
    fire: str | None = CAMPFIRE
    depth: int = 2
    shell: Region = LID


FIREPLACES: Final = (
    Fireplace(
        Region.corners((0, 1, 2), (0, 2, 4)), Direction.EAST, Region.corners((-2, 0, 2), (0, 4, 4))
    ),
    Fireplace(
        Region.corners((12, 1, 2), (12, 2, 4)),
        Direction.WEST,
        Region.corners((12, 0, 2), (14, 4, 4)),
    ),
    Fireplace(
        Region.corners((5, 1, 0), (7, 2, 0)), Direction.SOUTH, Region.corners((5, 0, -2), (7, 4, 0))
    ),
    Fireplace(
        Region.corners((5, 1, 6), (7, 2, 6)), Direction.NORTH, Region.corners((5, 0, 6), (7, 4, 8))
    ),
    Fireplace(
        Region.corners((0, 1, 0), (0, 2, 6)), Direction.EAST, Region.corners((-2, 0, 0), (0, 4, 6))
    ),
    Fireplace(
        Region.corners((3, 1, 0), (9, 2, 0)), Direction.SOUTH, Region.corners((3, 0, -2), (9, 4, 0))
    ),
    Fireplace(
        Region.corners((0, 1, 2), (0, 2, 4)),
        Direction.EAST,
        Region.corners((-2, 0, 2), (0, 4, 4)),
        materials=BARE_SURROUND,
    ),
    Fireplace(
        Region.corners((0, 1, 2), (0, 2, 4)),
        Direction.EAST,
        Region.corners((-2, 0, 2), (0, 4, 4)),
        fire=None,
    ),
    Fireplace(
        Region.corners((0, 1, 1), (0, 3, 5)),
        Direction.EAST,
        Region.corners((-3, 0, 1), (0, 4, 5)),
        depth=3,
    ),
    Fireplace(
        Region.corners((-20, -8, -28), (-20, -7, -26)),
        Direction.EAST,
        Region.corners((-22, -9, -28), (-20, -5, -26)),
        shell=NEGATIVE,
    ),
)
"""A run of three on each of the four walls, a run of seven on two of them, one with no
mantel, one with no fire, one three deep and three tall, and one below the origin."""


def bumped(fireplace: Fireplace) -> Built:
    place = lidded(fireplace.shell)
    box(place.b, fireplace.bump, WALL)
    return Built(place.grid, place.b, len(place.grid.events))


def apply_hearth(place: Built, fireplace: Fireplace) -> Region:
    return hearth(
        place.b,
        fireplace.face,
        fireplace.materials,
        outward=fireplace.outward,
        fire=fireplace.fire,
        depth=fireplace.depth,
    )


class Parts(NamedTuple):
    cavity: frozenset[Cell]
    back: frozenset[Cell]
    hearthstone: frozenset[Cell]
    room_side: frozenset[Cell]
    jambs: frozenset[Cell]
    bressummer: frozenset[Cell]
    mantel: frozenset[Cell]
    fire: Cell
    along: str


def parts_of(fireplace: Fireplace) -> Parts:
    """The hearth's cells written out per outward direction: positions along the run, courses
    up the face, and cells stepped inward (away from the room) or outward (into it)."""
    face, outward, depth = fireplace.face, fireplace.outward, fireplace.depth
    dx, _, dz = outward.step
    along_z = outward in (Direction.EAST, Direction.WEST)
    low, high = (face.min.z, face.max.z) if along_z else (face.min.x, face.max.x)
    y0, y1 = face.min.y, face.max.y

    def at(position: int, y: int, k: int) -> Cell:
        if along_z:
            return Cell(face.min.x - dx * k, y, position)
        return Cell(position, y, face.min.z - dz * k)

    inner = range(low + 1, high)
    return Parts(
        cavity=frozenset(
            at(p, y, k) for p in inner for y in range(y0, y1 + 1) for k in range(depth)
        ),
        back=frozenset(at(p, y, depth) for p in inner for y in range(y0, y1 + 1)),
        hearthstone=frozenset(at(p, y0 - 1, k) for p in inner for k in range(depth)),
        room_side=frozenset(at(p, y0 - 1, -1) for p in inner),
        jambs=frozenset(at(p, y, 0) for p in (low, high) for y in range(y0, y1 + 1)),
        bressummer=frozenset(at(p, y1 + 1, 0) for p in range(low, high + 1)),
        mantel=frozenset(at(p, y1 + 1, -1) for p in range(low, high + 1)),
        fire=at((low + high) // 2, y0, depth - 1),
        along="z" if along_z else "x",
    )


@pytest.mark.parametrize("fireplace", FIREPLACES, ids=lambda fp: f"{fp.outward}-{fp.face.size}")
def test_a_hearth_alone_in_a_solid_stack_is_the_fireplace_the_table_describes(
    fireplace: Fireplace,
) -> None:
    place = bumped(fireplace)
    parts = parts_of(fireplace)

    returned = apply_hearth(place, fireplace)

    lit = written(place)
    expected = (
        parts.cavity
        | parts.back
        | parts.hearthstone
        | parts.room_side
        | parts.jambs
        | parts.bressummer
        | (parts.mantel if fireplace.materials.declared(Role.TRIM) else frozenset[Cell]())
    )
    assert set(lit) == expected
    for cell in parts.cavity - {parts.fire}:
        assert lit[cell].name == AIR.name, cell
    for cell in parts.back | parts.hearthstone | parts.room_side:
        assert lit[cell].name == "minecraft:smooth_sandstone", cell
    for cell in parts.jambs:
        assert lit[cell] == BlockState.parse("dark_oak_log[axis=y]"), cell
    for cell in parts.bressummer:
        assert lit[cell] == BlockState.parse(f"dark_oak_log[axis={parts.along}]"), cell
    for cell in parts.mantel:
        if fireplace.materials.declared(Role.TRIM):
            assert lit[cell] == BlockState.parse("dark_oak_slab[type=top]"), cell
        else:
            assert is_air(place.grid, cell)
    fire = place.grid.get_block(*parts.fire)
    assert fire.name == ("minecraft:campfire" if fireplace.fire else AIR.name)
    assert all(cell in returned for cell in lit)


def test_over_a_chimney_a_hearth_dresses_the_open_cavity_and_changes_nothing_else() -> None:
    """The composition the note asks for: after a chimney on the shell's west wall, the hearth
    over the same face finds the cavity open, leaves the fire lit, and changes exactly the jambs,
    the bressummer, the mantel, the room-side hearthstone and the relined back and hearthstone."""
    place = lidded()
    chimney(place.b, WEST_STACK, STACK, firebox=Direction.EAST, hearth=1)
    before = {cell: state for cell, state in place.grid.blocks()}
    fireplace = Fireplace(HEARTH_FACE, Direction.EAST, WEST_STACK)
    parts = parts_of(fireplace)
    assert all(is_air(place.grid, cell) for cell in parts.cavity - {parts.fire})

    hearth(place.b, HEARTH_FACE, SURROUND, outward=Direction.EAST)

    after = {cell: state for cell, state in place.grid.blocks()}
    changed = {cell for cell in before | after if before.get(cell) != after.get(cell)}
    assert changed == (
        parts.jambs
        | parts.bressummer
        | parts.mantel
        | parts.room_side
        | parts.back
        | parts.hearthstone
    )
    assert all(is_air(place.grid, cell) for cell in parts.cavity - {parts.fire})
    assert after[parts.fire].name == "minecraft:campfire"


def test_a_hearth_carves_the_cavity_under_its_own_name_and_labels_the_mantel_with_it_too() -> None:
    fireplace = FIREPLACES[0]
    place = bumped(fireplace)

    apply_hearth(place, fireplace)

    carved = place.grid.events[place.prepared :]
    assert {event.label for event in carved} == {
        "box",
        "floor",
        "pillar",
        "beam",
        "light",
        "hearth",
    }
    parts = parts_of(fireplace)
    named = {Cell(event.x, event.y, event.z): event for event in carved if event.label == "hearth"}
    assert {cell for cell, event in named.items() if event.state.name != AIR.name} == parts.mantel
    assert {cell for cell, event in named.items() if event.state.name == AIR.name} == parts.cavity


def test_a_back_cell_that_is_air_is_refused_naming_it() -> None:
    """A hearth in the shell's bare west wall with nothing behind it: the wall is one thick."""
    place = lidded()

    with pytest.raises(BadFurnishing) as caught:
        hearth(place.b, HEARTH_FACE, SURROUND, outward=Direction.EAST)

    assert "(-2, 1, 2)" in str(caught.value)
    assert written(place) == {}


@pytest.mark.parametrize(
    ("face", "depth", "named"),
    [
        (Region.corners((0, 1, 2), (0, 2, 3)), 2, "runs 2"),
        (Region.corners((0, 1, 2), (0, 1, 4)), 2, "this face is 1"),
        (Region.corners((0, 1, 2), (0, 2, 4)), 0, "depth is 0"),
    ],
)
def test_a_face_that_cannot_carry_a_hearth_is_refused_naming_the_value(
    face: Region, depth: int, named: str
) -> None:
    fireplace = FIREPLACES[0]
    place = bumped(fireplace)

    with pytest.raises(BadFurnishing) as caught:
        hearth(place.b, face, SURROUND, outward=Direction.EAST, depth=depth)

    assert named in str(caught.value)


def test_a_hearth_region_thick_on_the_outward_axis_is_refused_naming_the_size() -> None:
    fireplace = FIREPLACES[0]
    place = bumped(fireplace)
    thick = Region.corners((-1, 1, 2), (0, 2, 4))

    with pytest.raises(BadFurnishing) as caught:
        hearth(place.b, thick, SURROUND, outward=Direction.EAST)

    assert str(thick.size) in str(caught.value)


def test_the_technique_hides_the_early_cottage_authors_bressummer_and_hearthstone() -> None:
    """The author opened the firebox with `box("air")`, lined it, laid a `floor` of stone
    bricks under it, put a `beam` of dark oak over it and lit a campfire. The hearth over the
    same stack face at the firebox courses lands its bressummer on exactly the author's beam
    cells and its room-side hearthstone on cells the author's own `floor` calls wrote."""
    grid = Grid()
    b = context(grid)
    cottage_early.ground(b)
    cottage_early.shell(b)
    cottage_early.chimney(b)
    authors_beam = {
        Cell(event.x, event.y, event.z)
        for event in grid.events
        if event.label == "beam"
        and grid.get_block(event.x, event.y, event.z).name.endswith("dark_oak_log")
    }
    authors_floor = {
        Cell(event.x, event.y, event.z) for event in grid.events if event.label == "floor"
    }
    prepared = len(grid.events)
    lo_z, hi_z = cottage_early.HEARTH_Z
    face = Region.corners((0, cottage_early.SILL, lo_z), (0, cottage_early.SILL + 1, hi_z))

    hearth(
        b,
        face,
        MaterialSet.of(cottage_early.TIMBER, secondary="stone_bricks"),
        outward=Direction.EAST,
    )

    bressummer = {
        Cell(event.x, event.y, event.z) for event in grid.events[prepared:] if event.label == "beam"
    }
    room_side = {
        Cell(event.x, event.y, event.z)
        for event in grid.events[prepared:]
        if event.label == "floor" and event.x == 1
    }
    assert bressummer == authors_beam
    assert room_side and room_side <= authors_floor


# --------------------------------------------------------------------- furnish ---

BEDROOM: Final = MaterialSet.of("red_bed", secondary="barrel", trim="red_carpet")
TABLE_SET: Final = MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs")
COUNTER_SET: Final = MaterialSet.of(
    [("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab"
)
SETS: Final = {Cluster.BED: BEDROOM, Cluster.TABLE: TABLE_SET, Cluster.COUNTER: COUNTER_SET}
SIZES: Final = {Cluster.BED: (2, 3, 1), Cluster.TABLE: (4, 3, 2), Cluster.COUNTER: (4, 1, 3)}
"""Across, deep and tall, per cluster, with every role declared."""
Y0: Final = 1


def footprint(across: int, deep: int, tall: int, facing: Direction) -> Region:
    """A footprint in the shell's north-west corner read against the facing: across runs along
    the wall the cluster backs onto, deep into the room."""
    if facing in (Direction.NORTH, Direction.SOUTH):
        return Region.sized((1, Y0, 1), width=across, height=tall, length=deep)
    return Region.sized((1, Y0, 1), width=deep, height=tall, length=across)


def at(region: Region, facing: Direction, a: int, d: int, y: int = Y0) -> Cell:
    if facing is Direction.SOUTH:
        return Cell(region.min.x + a, y, region.min.z + d)
    if facing is Direction.NORTH:
        return Cell(region.min.x + a, y, region.max.z - d)
    if facing is Direction.EAST:
        return Cell(region.min.x + d, y, region.min.z + a)
    return Cell(region.max.x - d, y, region.min.z + a)


def expected_cluster(
    cluster: Cluster, region: Region, facing: Direction
) -> dict[Cell, tuple[str, dict[str, str]]]:
    """Each cell the cluster writes, the block name it holds or a set of names, and the states
    the technique owns on it."""
    back = str(facing.opposite)
    across, deep, tall = SIZES[cluster]
    cells: dict[Cell, tuple[str, dict[str, str]]] = {}
    if cluster is Cluster.BED:
        cells[at(region, facing, 0, 0)] = ("red_bed", {"facing": back, "part": "head"})
        cells[at(region, facing, 0, 1)] = ("red_bed", {"facing": back, "part": "foot"})
        cells[at(region, facing, 1, 0)] = ("barrel", {})
        cells[at(region, facing, 0, 2)] = ("red_carpet", {})
    elif cluster is Cluster.TABLE:
        d = deep // 2
        for a in (0, across - 1):
            cells[at(region, facing, a, d)] = ("spruce_fence", {})
        for a in range(across):
            cells[at(region, facing, a, d, Y0 + 1)] = ("spruce_slab", {"type": "bottom"})
            cells[at(region, facing, a, d - 1)] = ("spruce_stairs", {"facing": back})
            cells[at(region, facing, a, d + 1)] = ("spruce_stairs", {"facing": str(facing)})
    else:
        for a in range(across):
            cells[at(region, facing, a, 0)] = ("counter", {})
            cells[at(region, facing, a, 0, Y0 + tall - 1)] = ("spruce_slab", {"type": "top"})
    return cells


COUNTER_BLOCKS: Final = {"minecraft:barrel", "minecraft:crafting_table", "minecraft:smoker"}


@pytest.mark.parametrize("facing", HORIZONTAL, ids=str)
@pytest.mark.parametrize("cluster", list(Cluster), ids=str)
def test_each_cluster_writes_exactly_the_cells_of_the_table_with_their_states(
    cluster: Cluster, facing: Direction
) -> None:
    place = lidded()
    region = footprint(*SIZES[cluster], facing)
    expected = expected_cluster(cluster, region, facing)

    returned = furnish(place.b, region, SETS[cluster], cluster=cluster, facing=facing)

    lit = written(place)
    assert set(lit) == set(expected)
    for cell, (name, owned) in expected.items():
        state = lit[cell]
        if name == "counter":
            assert state.name in COUNTER_BLOCKS, cell
            if "facing" in default_registry().entry(state.name).properties:
                assert state.get("facing") == str(facing), cell
        else:
            assert state.name == f"minecraft:{name}", cell
        for key, value in owned.items():
            assert state.get(key) == value, (cell, key)
    assert returned == region
    assert {event.label for event in place.grid.events[place.prepared :]} == {"place"}


@pytest.mark.parametrize(
    ("cluster", "size", "materials"),
    [
        (Cluster.BED, (1, 2, 1), "red_bed"),
        (Cluster.TABLE, (2, 1, 2), MaterialSet.of("spruce_slab", secondary="spruce_fence")),
        (Cluster.COUNTER, (1, 1, 1), "barrel"),
    ],
    ids=str,
)
def test_the_smallest_legal_region_per_cluster_lays_the_primary_parts_and_no_more(
    cluster: Cluster, size: tuple[int, int, int], materials: MaterialSet | str
) -> None:
    place = lidded()
    region = footprint(*size, Direction.SOUTH)

    furnish(place.b, region, materials, cluster=cluster, facing=Direction.SOUTH)

    lit = written(place)
    assert lit
    assert all(cell in region for cell in lit)
    if cluster is Cluster.TABLE:
        assert len(lit) == 4
    else:
        assert len(lit) == 2 if cluster is Cluster.BED else len(lit) == 1


@pytest.mark.parametrize(
    ("cluster", "size", "materials", "named"),
    [
        (Cluster.BED, (2, 1, 1), BEDROOM, "2 deep"),
        (Cluster.BED, (1, 2, 1), MaterialSet.of("red_bed", secondary="barrel"), "2 across"),
        (Cluster.BED, (1, 2, 1), MaterialSet.of("red_bed", trim="red_carpet"), "3 deep"),
        (Cluster.TABLE, (1, 3, 2), TABLE_SET, "2 across"),
        (Cluster.TABLE, (4, 3, 1), TABLE_SET, "2 tall"),
        (Cluster.TABLE, (4, 1, 2), TABLE_SET, "3 deep"),
        (Cluster.COUNTER, (4, 1, 1), COUNTER_SET, "2 tall"),
        (Cluster.BED, (2, 3, 1), MaterialSet.of("spruce_planks"), "not one"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_a_footprint_too_small_for_the_cluster_or_a_role_is_refused_naming_the_size(
    cluster: Cluster, size: tuple[int, int, int], materials: MaterialSet, named: str
) -> None:
    place = lidded()
    region = footprint(*size, Direction.SOUTH)

    with pytest.raises(BadFurnishing) as caught:
        furnish(place.b, region, materials, cluster=cluster, facing=Direction.SOUTH)

    assert named in str(caught.value)
    assert written(place) == {}


def test_a_cluster_facing_up_is_refused_naming_the_four_walls() -> None:
    place = lidded()

    with pytest.raises(BadFurnishing) as caught:
        furnish(
            place.b,
            footprint(2, 3, 1, Direction.SOUTH),
            BEDROOM,
            cluster=Cluster.BED,
            facing=Direction.UP,
        )

    assert "north, east, south, west" in str(caught.value)


def test_a_weighted_counter_draws_per_cell_and_differs_between_seeds_while_the_others_do_not() -> (
    None
):
    def run(cluster: Cluster, seed: int) -> dict[Cell, BlockState]:
        place = lidded(seed=seed)
        region = footprint(*SIZES[cluster], Direction.SOUTH)
        furnish(place.b, region, SETS[cluster], cluster=cluster, facing=Direction.SOUTH)
        return written(place)

    counters = [run(Cluster.COUNTER, seed) for seed in (1, 2, 3, 4)]
    assert any(first != second for first in counters for second in counters)
    assert len({state.name for lit in counters for cell, state in lit.items() if cell.y == Y0}) > 1
    for cluster in (Cluster.BED, Cluster.TABLE):
        assert run(cluster, 1) == run(cluster, 2)


# ------------------------------------------------------------------ paste lane ---

STAIRWELL_T1_CORNER: Final = Cell(3112, GROUND_Y, 1000)
STAIRWELL_T2_CORNER: Final = Cell(3176, GROUND_Y, 1000)
ROOM_T1_CORNER: Final = Cell(3240, GROUND_Y, 1000)
ROOM_T2_CORNER: Final = Cell(3304, GROUND_Y, 1000)


def railed_stairwell() -> Grid:
    """The two-storey shell with a railed flight of five and nothing else: fence posts beside a
    stair's side, over its back and around an open well, which is the neighbour set no earlier
    case has pasted."""
    place = storeyed()
    apply(place, FLIGHTS[-4])
    return place.grid


@pytest.mark.paste
def test_t1_a_pasted_stairwell_reads_back_as_written(paste_session: PasteSession) -> None:
    settled = finalize(railed_stairwell())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, STAIRWELL_T1_CORNER, "techniques-stairwell")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_connects_a_placed_rail_around_a_well_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    grid = railed_stairwell()

    read = paste_session.place(grid, STAIRWELL_T2_CORNER, "techniques-stairwell-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


def furnished_room() -> Grid:
    """The sheet's shell with the furnish row's three clusters, the lantern rhythm and a gable
    roof: a bed pair, a carpet, fence legs under a bottom slab, stair seats, a top-slab shelf and
    lanterns under a lid, which is the neighbour set no earlier case has pasted as a room."""
    place = lidded()
    techniques.furnished(place.b, LID)
    techniques.lit(place.b, LID)
    gable_roof(place.b, LID, techniques.ROOF, ends=WALL)
    return place.grid


@pytest.mark.paste
def test_t1_a_pasted_furnished_room_reads_back_as_written(paste_session: PasteSession) -> None:
    settled = finalize(furnished_room())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, ROOM_T1_CORNER, "techniques-room")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_keeps_a_placed_furnished_room_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    grid = furnished_room()

    read = paste_session.place(grid, ROOM_T2_CORNER, "techniques-room-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


def test_the_techniques_are_exported_from_the_api_under_their_own_names() -> None:
    for name in ("stairwell", "hearth", "furnish", "light_rhythm"):
        assert name in api.__all__
        assert getattr(api, name).__name__ == name
        assert api.entry(name).kind is api.Kind.TECHNIQUE
    assert "BadFurnishing" in api.__all__
    assert "Cluster" in api.__all__
