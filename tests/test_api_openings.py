"""What the three opening primitives guarantee about the grid they wrote.

The spread is the wall faces a blueprint actually meets: a long south face, a short one, an east
face, a two-storey face, one that fits its openings exactly and one with a leftover, and one at
negative coordinates. No property-testing library is installed and none is being added, so a
property here is a loop over that spread, the way `tests/test_api_region.py` states its own.

The division of labour with the finalizer is what most of these say twice: the primitive writes
`facing`, `half` and `open`, and `hinge`, `shape` and every connection side are the finalizer's
(P1 D7). The `paste`-marked cases at the bottom are where the game is asked whether the
finalizer was right about a door's hinge and a pane's sides.
"""

import random
from itertools import pairwise
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.materials import MaterialSet
from baumeister.api.openings import BadOpening, door, doorway, window, window_grid
from baumeister.api.region import Direction, Region
from baumeister.blueprint import BuildContext
from baumeister.drop import DATA_VERSION
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from baumeister.schematic import Size, relative_cells
from fixtures.paste import GROUND_Y, PasteSession, mismatches, with_finalized_doors

LONG_SOUTH: Final = Region.corners((0, 1, 0), (14, 4, 0))
SHORT_SOUTH: Final = Region.corners((0, 1, 0), (3, 4, 0))
EAST_FACE: Final = Region.corners((5, 1, 0), (5, 5, 9))
TWO_STOREY: Final = Region.corners((0, 1, 0), (9, 8, 0))
EXACT: Final = Region.corners((0, 0, 0), (8, 3, 0))
LEFTOVER: Final = Region.corners((0, 0, 0), (9, 4, 0))
NEGATIVE: Final = Region.corners((-7, -3, -9), (-7, 1, -2))

FACES: Final = (LONG_SOUTH, SHORT_SOUTH, EAST_FACE, TWO_STOREY, EXACT, LEFTOVER, NEGATIVE)
"""Every wall face a window grid has to survive, each one thick on x or z and each holding one."""


class Shape(NamedTuple):
    """One way of laying a grid out: the opening's size, the wall between two, the wall at the
    edge. Every shape here fits every face in FACES, so the two are crossed."""

    width: int
    height: int
    gap: int
    margin: int


SHAPES: Final = (Shape(1, 2, 2, 1), Shape(2, 3, 1, 0), Shape(1, 1, 2, 1), Shape(2, 2, 1, 1))
"""The default, a wide one flush to the edge, single cells, and a pair with a one-cell margin."""

SEEDS: Final = tuple(range(10))
DOOR_SET: Final = MaterialSet.of(["oak_door", "spruce_door", "iron_door"])
GLAZING_SET: Final = MaterialSet.of(["glass", "glass_pane"])
WALL: Final = "cobblestone"


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


def built(seed: int = 0) -> Built:
    grid = Grid()
    return Built(grid, BuildContext(grid, random.Random(seed), default_registry()))


def labels(place: Built) -> list[str | None]:
    return [event.label for event in place.grid.events]


def states(place: Built) -> dict[Cell, str]:
    return {cell: str(state) for cell, state in place.grid.blocks()}


def starts(openings: tuple[Region, ...], axis: str) -> list[int]:
    seen = {getattr(opening.min, axis) for opening in openings}
    return sorted(seen)


def across_axis(region: Region) -> str:
    return "x" if region.width >= region.length else "z"


def size_on(region: Region, axis: str) -> int:
    return region.width if axis == "x" else region.length


def wall(place: Built, region: Region) -> None:
    """The raw-verb wall an opening goes through. Raw on purpose: massing is another branch."""
    place.b.fill(
        region.min.x, region.min.y, region.min.z, region.max.x, region.max.y, region.max.z, WALL
    )


def test_a_door_is_two_matched_halves_with_no_hinge_of_its_own() -> None:
    place = built()

    written = door(place.b, (3, 1, 0), Direction.SOUTH)

    lower = place.grid.get_block(3, 1, 0)
    upper = place.grid.get_block(3, 2, 0)
    assert written == Region.corners((3, 1, 0), (3, 2, 0))
    assert lower.name == upper.name == "minecraft:oak_door"
    assert (lower.get("half"), upper.get("half")) == ("lower", "upper")
    assert lower.get("facing") == upper.get("facing") == "south"
    assert lower.get("hinge") is None and upper.get("hinge") is None
    assert lower.get("open") is None and upper.get("open") is None


@pytest.mark.parametrize("seed", SEEDS)
def test_a_door_from_a_weighted_set_draws_one_block_for_both_halves(seed: int) -> None:
    """DP16: two different blocks stacked would make finalize refuse the whole build."""
    place = built(seed)

    door(place.b, (0, 0, 0), Direction.NORTH, DOOR_SET)

    assert place.grid.get_block(0, 0, 0).name == place.grid.get_block(0, 1, 0).name


def test_an_opened_door_keeps_open_on_both_halves_because_open_is_the_blueprints() -> None:
    place = built()

    door(place.b, (0, 0, 0), Direction.WEST, opened=True)

    assert place.grid.get_block(0, 0, 0).get("open") == "true"
    assert place.grid.get_block(0, 1, 0).get("open") == "true"


def test_a_door_in_a_wall_finalizes_to_a_hinge_and_keeps_what_the_blueprint_owns() -> None:
    place = built()
    wall(place, Region.corners((0, 1, 0), (6, 2, 0)))
    door(place.b, (3, 1, 0), Direction.SOUTH, opened=True)

    settled = finalize(place.grid)

    lower = settled.get_block(3, 1, 0)
    upper = settled.get_block(3, 2, 0)
    assert lower.get("hinge") in ("left", "right")
    assert lower.get("hinge") == upper.get("hinge")
    assert lower.get("facing") == upper.get("facing") == "south"
    assert lower.get("open") == upper.get("open") == "true"


@pytest.mark.parametrize("facing", [Direction.UP, Direction.DOWN])
def test_a_door_facing_up_or_down_is_refused_naming_the_direction(facing: Direction) -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        door(place.b, (0, 0, 0), facing)

    assert str(facing) in str(caught.value)


@pytest.mark.parametrize("region", FACES)
def test_a_window_glazes_exactly_its_region_and_hands_it_back(region: Region) -> None:
    place = built()

    written = window(place.b, region)

    assert written == region
    assert set(dict(place.grid.blocks())) == set(region.cells())


@pytest.mark.parametrize("region", FACES)
@pytest.mark.parametrize("shape", SHAPES)
def test_a_window_grid_spaces_its_openings_evenly_inside_the_face(
    region: Region, shape: Shape
) -> None:
    place = built()

    openings = window_grid(
        place.b,
        region,
        width=shape.width,
        height=shape.height,
        gap=shape.gap,
        margin=shape.margin,
    )

    axis = across_axis(region)
    usable = size_on(region, axis) - 2 * shape.margin
    across = starts(openings, axis)
    up = starts(openings, "y")
    assert openings
    assert len(across) == (usable + shape.gap) // (shape.width + shape.gap)
    assert len(openings) == len(across) * len(up)
    for opening in openings:
        assert opening.min in region and opening.max in region
        assert size_on(opening, axis) == shape.width
        assert opening.height == shape.height
    for first, second in pairwise(across):
        assert second - first == shape.width + shape.gap
    for first, second in pairwise(up):
        assert second - first == shape.height + shape.gap


@pytest.mark.parametrize("region", FACES)
@pytest.mark.parametrize("shape", SHAPES)
def test_a_window_grids_two_end_margins_differ_by_at_most_one(region: Region, shape: Shape) -> None:
    place = built()

    openings = window_grid(
        place.b,
        region,
        width=shape.width,
        height=shape.height,
        gap=shape.gap,
        margin=shape.margin,
    )

    axis = across_axis(region)
    across = starts(openings, axis)
    near = across[0] - getattr(region.min, axis)
    far = getattr(region.max, axis) - (across[-1] + shape.width - 1)
    assert abs(near - far) <= 1
    assert min(near, far) >= shape.margin


def test_a_face_too_small_for_one_opening_is_refused_naming_both_sizes() -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        window_grid(place.b, Region.corners((0, 0, 0), (1, 1, 0)), width=3, height=4)

    message = str(caught.value)
    assert "(2, 2, 1)" in message
    assert "3 by 4" in message


def test_a_region_thick_on_both_horizontal_axes_is_refused() -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        window_grid(place.b, Region.sized((0, 0, 0), width=4, height=4, length=4))

    assert "one cell thick on x or z" in str(caught.value)


@pytest.mark.parametrize(
    ("name", "shape"),
    [
        ("width", Shape(0, 2, 2, 1)),
        ("height", Shape(1, 0, 2, 1)),
        ("gap", Shape(1, 2, -1, 1)),
        ("margin", Shape(1, 2, 2, -1)),
    ],
)
def test_an_opening_shape_that_cannot_be_laid_out_is_refused_naming_the_value(
    name: str, shape: Shape
) -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        window_grid(
            place.b,
            LONG_SOUTH,
            width=shape.width,
            height=shape.height,
            gap=shape.gap,
            margin=shape.margin,
        )

    assert name in str(caught.value)


def test_every_cell_a_window_grid_writes_is_labelled_window_not_window_grid() -> None:
    """DP7: the innermost registered function wins, so a sill technique reads `window` later."""
    place = built()

    window_grid(place.b, EXACT)

    assert set(labels(place)) == {"window"}


def test_every_cell_a_door_writes_is_labelled_door() -> None:
    place = built()

    door(place.b, (0, 0, 0), Direction.EAST)

    assert labels(place) == ["door", "door"]


def test_the_same_seed_gives_the_same_cells_and_states_for_all_three_primitives() -> None:
    def run(seed: int) -> dict[Cell, str]:
        place = built(seed)
        window(place.b, SHORT_SOUTH, GLAZING_SET)
        window_grid(place.b, LONG_SOUTH, GLAZING_SET)
        door(place.b, (0, 6, 0), Direction.SOUTH, DOOR_SET)
        return states(place)

    assert run(4) == run(4)
    assert run(4) != run(5)


def bounding(cells: set[Cell]) -> Region:
    return Region.corners(
        (min(c.x for c in cells), min(c.y for c in cells), min(c.z for c in cells)),
        (max(c.x for c in cells), max(c.y for c in cells), max(c.z for c in cells)),
    )


DOORWAY_WALL: Final = Region.corners((0, 0, 4), (8, 3, 4))
"""A wall on z, so a doorway through it is thin on z and its run is x."""

PARTITION: Final = Region.corners((4, 0, 0), (4, 3, 8))
"""The same wall turned, so the thin axis and the run swap and the arithmetic is crossed."""

DOORWAYS: Final = (
    (DOORWAY_WALL, Region.corners((3, 0, 4), (3, 1, 4)), "x"),
    (PARTITION, Region.corners((4, 0, 6), (4, 2, 6)), "z"),
    (DOORWAY_WALL, Region.corners((5, 1, 4), (6, 2, 4)), "x"),
)
"""One cell wide in a wall on z, one in the same wall turned, and a two-wide one off the floor."""

JAMB: Final = MaterialSet.of("dark_oak_log")


def walled(region: Region) -> Built:
    place = built()
    wall(place, region)
    return place


def jamb_cells(hole: Region, across: str) -> set[Cell]:
    """The two columns beside the hole in the wall plane, at every course of it."""
    if across == "x":
        return {
            Cell(x, y, z)
            for x in (hole.min.x - 1, hole.max.x + 1)
            for z in range(hole.min.z, hole.max.z + 1)
            for y in range(hole.min.y, hole.max.y + 1)
        }
    return {
        Cell(x, y, z)
        for z in (hole.min.z - 1, hole.max.z + 1)
        for x in range(hole.min.x, hole.max.x + 1)
        for y in range(hole.min.y, hole.max.y + 1)
    }


def lintel_cells(hole: Region, across: str) -> set[Cell]:
    y = hole.max.y + 1
    if across == "x":
        return {
            Cell(x, y, z)
            for x in range(hole.min.x - 1, hole.max.x + 2)
            for z in range(hole.min.z, hole.max.z + 1)
        }
    return {
        Cell(x, y, z)
        for z in range(hole.min.z - 1, hole.max.z + 2)
        for x in range(hole.min.x, hole.max.x + 1)
    }


@pytest.mark.parametrize(("region", "hole", "across"), DOORWAYS, ids=lambda case: str(case))
def test_a_doorway_with_no_materials_leaves_the_hole_air_and_writes_nothing_else(
    region: Region, hole: Region, across: str
) -> None:
    """The thing nothing in the vocabulary did: the hole, and only the hole."""
    place = walled(region)
    standing = set(dict(place.grid.blocks()))

    written = doorway(place.b, hole)

    assert set(dict(place.grid.blocks())) == standing - set(hole.cells())
    assert all(cell not in place.grid for cell in hole.cells())
    assert written == hole
    assert across in ("x", "z")


@pytest.mark.parametrize(("region", "hole", "across"), DOORWAYS, ids=lambda case: str(case))
def test_a_dressed_doorway_writes_jambs_and_a_lintel_and_nothing_under_the_hole(
    region: Region, hole: Region, across: str
) -> None:
    """The course below the hole is the whole reason this primitive exists: it is never a sill."""
    place = walled(region)
    jambs, lintel = jamb_cells(hole, across), lintel_cells(hole, across)
    under = {Cell(cell.x, hole.min.y - 1, cell.z) for cell in jambs | lintel | set(hole.cells())}
    before = {cell: state for cell, state in place.grid.blocks() if cell in under}

    written = doorway(place.b, hole, JAMB)

    cells = dict(place.grid.blocks())
    assert all(cells[cell].name == "minecraft:dark_oak_log" for cell in jambs | lintel)
    assert all(cells.get(cell) == state for cell, state in before.items())
    assert all(cell not in place.grid for cell in hole.cells())
    assert set(hole.cells()) | jambs | lintel <= set(written.cells())


@pytest.mark.parametrize(("region", "hole", "across"), DOORWAYS, ids=lambda case: str(case))
def test_a_doorway_returns_a_box_holding_every_cell_it_wrote_and_nothing_outside_it(
    region: Region, hole: Region, across: str
) -> None:
    place = walled(region)
    prepared = len(place.grid.events)

    written = doorway(place.b, hole, JAMB)

    touched = {Cell(event.x, event.y, event.z) for event in place.grid.events[prepared:]}
    reached = set(hole.cells()) | jamb_cells(hole, across) | lintel_cells(hole, across)
    assert touched == reached
    assert set(written.cells()) == set(bounding(reached).cells())


def test_a_jamb_stands_upright_and_a_lintel_lays_its_grain_along_the_opening() -> None:
    """The one arithmetic a dressed opening and a plain one share, asked of both axes."""
    for region, hole, across in DOORWAYS:
        place = walled(region)

        doorway(place.b, hole, JAMB)

        cells = dict(place.grid.blocks())
        assert all(cells[cell].get("axis") == "y" for cell in jamb_cells(hole, across))
        assert all(cells[cell].get("axis") == across for cell in lintel_cells(hole, across))


@pytest.mark.parametrize("part", ["jambs", "lintel"])
def test_each_part_of_a_doorway_switches_off_on_its_own(part: str) -> None:
    """Asked of the writes and not of the grid, because the wall already stands in those cells."""
    region, hole, across = DOORWAYS[0]
    place = walled(region)
    prepared = len(place.grid.events)

    doorway(place.b, hole, JAMB, **{part: False})

    touched = {Cell(event.x, event.y, event.z) for event in place.grid.events[prepared:]}
    dropped = jamb_cells(hole, across) if part == "jambs" else lintel_cells(hole, across)
    kept = lintel_cells(hole, across) if part == "jambs" else jamb_cells(hole, across)
    assert not touched & dropped
    assert kept <= touched


def test_a_doorway_thick_on_both_horizontal_axes_is_refused_naming_the_size() -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        doorway(place.b, Region.sized((0, 0, 0), width=3, height=2, length=3))

    message = str(caught.value)
    assert "a doorway" in message
    assert "(3, 2, 3)" in message


def test_every_cell_a_doorway_writes_carries_its_own_name() -> None:
    region, hole, _ = DOORWAYS[0]
    place = walled(region)
    prepared = len(place.grid.events)

    doorway(place.b, hole, JAMB)

    assert {event.label for event in place.grid.events[prepared:]} == {"doorway"}


def test_every_opening_is_exported_from_the_api_under_its_own_name() -> None:
    for name in ("door", "doorway", "window", "window_grid"):
        assert name in api.__all__
        assert getattr(api, name).__name__ == name
        assert api.entry(name).kind is api.Kind.PRIMITIVE


DOOR_WALL: Final = Region.corners((0, 0, 0), (6, 3, 0))
GRID_WALL: Final = Region.corners((0, 0, 0), (8, 3, 0))

T1_DOOR_CORNER: Final = Cell(2472, GROUND_Y, 1000)
T2_DOOR_CORNER: Final = Cell(2536, GROUND_Y, 1000)
T1_GRID_CORNER: Final = Cell(2600, GROUND_Y, 1000)
T2_GRID_CORNER: Final = Cell(2664, GROUND_Y, 1000)


def door_in_a_wall() -> Grid:
    """A cobblestone wall with a door through it: the hinge rule reads the blocks either side."""
    place = built()
    wall(place, DOOR_WALL)
    door(place.b, (3, 1, 0), Direction.SOUTH)
    return place.grid


def panes_in_a_wall() -> Grid:
    """The same idea for the pane rule: a grid of glass panes with cobblestone around each."""
    place = built()
    wall(place, GRID_WALL)
    window_grid(place.b, GRID_WALL)
    return place.grid


@pytest.mark.paste
def test_t1_a_wall_with_a_door_reads_back_as_written(paste_session: PasteSession) -> None:
    settled = finalize(door_in_a_wall())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, T1_DOOR_CORNER, "openings-door")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_hinges_a_placed_door_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    """The game computes a hinge only for a player, so T2 sends the finalizer's door (DV1)."""
    grid = door_in_a_wall()
    settled = finalize(grid)
    placed = with_finalized_doors(grid, settled, default_registry())

    read = paste_session.place(placed, T2_DOOR_CORNER, "openings-door-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(settled)) == []


@pytest.mark.paste
def test_t1_a_wall_with_a_window_grid_reads_back_as_written(paste_session: PasteSession) -> None:
    settled = finalize(panes_in_a_wall())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, T1_GRID_CORNER, "openings-window-grid")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_connects_placed_panes_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    grid = panes_in_a_wall()

    read = paste_session.place(grid, T2_GRID_CORNER, "openings-window-grid-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []
