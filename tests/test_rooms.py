"""What a room is, stated as the things that are not one.

Each of the five tests gets a hand-built grid that fails exactly it, because a derivation that
accepts everything enclosed would call a chimney flue and the sky under a porch roof rooms. The
rest is invariants across every grid that does have rooms, in `tests/test_finalize.py`'s shape: a
table of builders and a property asserted over all of them, rather than an expected value per
case.

The gate house is the done-condition and is asserted by count and shape only, never by cell. A
test here that went looking for a planted defect would replace the thing the P2 gate measures.
"""

from collections.abc import Callable

import pytest

from baumeister.block import BlockState
from baumeister.grid import AIR, Bounds, Cell, Grid
from baumeister.palette import default_tiers
from baumeister.registry import ShapeFamily, default_registry
from baumeister.rooms import ROOM_MIN_CELLS, RoomReport, derive_rooms

GridFactory = Callable[[str], Grid]

STONE = BlockState("stone")
PLANKS = BlockState("oak_planks")

SIDE = 6
"""The far corner of a 7x7 plan, so the interior is 5x5 and comfortably past ROOM_MIN_CELLS."""

STOREY = 4
INTERIOR = 25

CLEAN = "gate_p2"
DEFECTS = "gate_p2_defects"
GATE_ROOMS = 5
GATE_FLOORS = [0, 4]
GATE_CUTS = [4, 9]
GATE_PER_STOREY = [3, 2]

HALF = "half"
LOWER = "lower"


def walls(grid: Grid, floor: int) -> None:
    for y in range(floor + 1, floor + STOREY):
        grid.fill(0, y, 0, SIDE, y, 0, STONE)
        grid.fill(0, y, SIDE, SIDE, y, SIDE, STONE)
        grid.fill(0, y, 0, 0, y, SIDE, STONE)
        grid.fill(SIDE, y, 0, SIDE, y, SIDE, STONE)


def walled_box() -> Grid:
    """A floor, a wall ring and a lid: the plainest thing that is a room."""
    grid = Grid()
    grid.fill(0, 0, 0, SIDE, 0, SIDE, PLANKS)
    walls(grid, 0)
    grid.fill(0, STOREY, 0, SIDE, STOREY, SIDE, PLANKS)
    return grid


def courtyard() -> Grid:
    """The same walls with the sky over them. Roofless, so not a storey and not a room."""
    grid = Grid()
    grid.fill(0, 0, 0, SIDE, 0, SIDE, PLANKS)
    walls(grid, 0)
    return grid


def shaft() -> Grid:
    """A lidded shaft with no floor: a roof cavity, air standing on air."""
    grid = Grid()
    walls(grid, -1)
    grid.fill(0, STOREY - 1, 0, SIDE, STOREY - 1, SIDE, PLANKS)
    return grid


def nook() -> Grid:
    """A three-cell pocket in masonry, floored, roofed and enclosed, and still not a place."""
    grid = Grid()
    grid.fill(0, 0, 0, 4, 2, 4, STONE)
    for z in (1, 2, 3):
        grid.set_block(2, 1, z, AIR)
    return grid


def overhang() -> Grid:
    """A walled box under a roof that oversails it by one on every side.

    The sky beside the eaves is enclosed air at the same course as the room and reaches the
    frame's rim, which is the whole reason the first test exists.
    """
    grid = walled_box()
    grid.fill(-1, STOREY, -1, SIDE + 1, STOREY, SIDE + 1, PLANKS)
    return grid


def two_storeys(*, opening: bool = True) -> Grid:
    """Two walled storeys with one cell of the upper floor carved out, which is a stairwell.

    The case a whole-volume flood fill gets wrong: the air runs from the lower room straight
    into the upper one, and a fill that followed it would report one room over two floors.
    """
    grid = Grid()
    for storey in range(2):
        floor = storey * STOREY
        grid.fill(0, floor, 0, SIDE, floor, SIDE, PLANKS)
        walls(grid, floor)
    grid.fill(0, 2 * STOREY, 0, SIDE, 2 * STOREY, SIDE, PLANKS)
    if opening:
        grid.set_block(3, STOREY, 3, AIR)
    return grid


WITH_ROOMS: dict[str, Callable[[], Grid]] = {
    "walled_box": walled_box,
    "overhang": overhang,
    "two_storeys": two_storeys,
    "two_storeys_sealed": lambda: two_storeys(opening=False),
}
"""Hand-built grids that do have rooms. The fixtures are added to this by `every_grid`."""

FIXTURES_WITH_ROOMS = ("hut", CLEAN, DEFECTS)
FIXTURES_WITHOUT_ROOMS = ("gate_p1", "coverage")


@pytest.fixture
def every_grid(fixture_grid: GridFactory) -> dict[str, Grid]:
    """Every grid in the repository that has an interior, hand-built and built alike."""
    grids = {name: build() for name, build in WITH_ROOMS.items()}
    grids.update({name: fixture_grid(name) for name in FIXTURES_WITH_ROOMS})
    return grids


def frame(grid: Grid) -> Bounds:
    bounds = grid.bounds()
    assert bounds is not None
    return bounds


def world(cell: Cell, bounds: Bounds) -> Cell:
    return Cell(cell.x + bounds.min.x, cell.y + bounds.min.y, cell.z + bounds.min.z)


def test_a_walled_box_is_one_room_read_at_the_course_above_its_floor() -> None:
    report = derive_rooms(walled_box())

    assert len(report.storeys) == 1
    (room,) = report.rooms
    assert (room.floor_y, room.plan_y, room.ceiling_y) == (0, 1, STOREY)
    assert room.cells == INTERIOR
    assert room.height == STOREY - 1


def test_the_same_room_is_reported_once_and_not_once_per_course() -> None:
    """The interior is air at three courses; a pass that forgot what it had claimed says three."""
    report = derive_rooms(walled_box())

    assert len(report.rooms) == 1


def test_a_roofless_courtyard_is_not_a_room() -> None:
    """The lid is the whole difference between this and `walled_box`, which is one room."""
    assert derive_rooms(courtyard()).storeys == ()
    assert derive_rooms(walled_box()).rooms


def test_air_standing_on_air_is_not_a_room() -> None:
    floored = shaft()
    floored.fill(0, 0, 0, SIDE, 0, SIDE, PLANKS)

    assert derive_rooms(shaft()).storeys == ()
    assert derive_rooms(floored).rooms


def test_a_pocket_smaller_than_the_minimum_is_a_nook_and_not_a_room() -> None:
    wider = nook()
    wider.set_block(3, 1, 2, AIR)
    wider.set_block(3, 1, 3, AIR)

    assert derive_rooms(nook()).storeys == ()
    assert derive_rooms(wider).rooms


def test_the_sky_beside_an_eave_reaches_the_frame_and_is_not_a_room() -> None:
    report = derive_rooms(overhang())
    bounds = frame(overhang())
    width, _, length = bounds.size

    (room,) = report.rooms
    assert room.cells == INTERIOR
    for column, row in room.footprint:
        assert column not in (0, width - 1)
        assert row not in (0, length - 1)


def test_a_stairwell_leaves_two_rooms_on_two_floors_and_not_one_spanning_both() -> None:
    """A whole-volume fill follows the opening upstairs and reports one room; this is the
    invariant that would break if it did."""
    report = derive_rooms(two_storeys())

    assert [storey.floor_y for storey in report.storeys] == [0, STOREY]
    assert [len(storey.rooms) for storey in report.storeys] == [1, 1]
    assert {room.plan_y for room in report.rooms} == {1, STOREY + 1}


def test_an_empty_grid_has_no_rooms_and_does_not_raise() -> None:
    assert derive_rooms(Grid()) == RoomReport(storeys=())


@pytest.mark.parametrize("name", FIXTURES_WITHOUT_ROOMS)
def test_a_build_with_no_enclosed_air_has_no_rooms(name: str, fixture_grid: GridFactory) -> None:
    assert derive_rooms(fixture_grid(name)).storeys == ()


def test_every_room_stands_on_the_course_below_the_one_it_was_read_at(
    every_grid: dict[str, Grid],
) -> None:
    for name, grid in every_grid.items():
        for room in derive_rooms(grid).rooms:
            assert room.floor_y == room.plan_y - 1, name
            assert room.ceiling_y > room.plan_y, name
            assert room.cells >= ROOM_MIN_CELLS, name


def test_no_two_rooms_on_one_storey_share_a_cell(every_grid: dict[str, Grid]) -> None:
    for name, grid in every_grid.items():
        for storey in derive_rooms(grid).storeys:
            claimed: set[tuple[int, int]] = set()
            for room in storey.rooms:
                assert not claimed & room.footprint, name
                claimed |= room.footprint


def test_a_storeys_standing_is_the_footprint_of_its_rooms(every_grid: dict[str, Grid]) -> None:
    for name, grid in every_grid.items():
        for storey in derive_rooms(grid).storeys:
            assert storey.standing == sum(len(room.footprint) for room in storey.rooms), name


def test_every_door_a_room_names_is_the_lower_half_of_a_door(
    every_grid: dict[str, Grid],
) -> None:
    registry = default_registry()
    for name, grid in every_grid.items():
        bounds = frame(grid)
        for room in derive_rooms(grid).rooms:
            for door in room.doors:
                state = grid.get_block(*world(door, bounds))
                assert registry.family(state.name) is ShapeFamily.DOOR, name
                assert state.get(HALF) == LOWER, name


def test_every_light_a_room_names_is_a_light_emitting_block(
    every_grid: dict[str, Grid],
) -> None:
    lights = default_tiers().lights()
    for name, grid in every_grid.items():
        bounds = frame(grid)
        for room in derive_rooms(grid).rooms:
            for light in room.lights:
                assert grid.get_block(*world(light, bounds)).name in lights, name


def test_a_room_is_numbered_the_same_way_every_time(every_grid: dict[str, Grid]) -> None:
    """Reading order projected flat, so a lint finding that names room 4 finds room 4."""
    for name, grid in every_grid.items():
        for storey in derive_rooms(grid).storeys:
            corners = [
                min((row, column) for column, row in room.footprint) for room in storey.rooms
            ]
            assert corners == sorted(corners), name


@pytest.mark.parametrize("twin", [CLEAN, DEFECTS])
def test_the_gate_house_is_five_rooms_over_two_storeys(
    twin: str, fixture_grid: GridFactory
) -> None:
    report = derive_rooms(fixture_grid(twin))

    assert len(report.rooms) == GATE_ROOMS
    assert [storey.floor_y for storey in report.storeys] == GATE_FLOORS
    assert [storey.cut_y for storey in report.storeys] == GATE_CUTS
    assert [len(storey.rooms) for storey in report.storeys] == GATE_PER_STOREY


def test_every_room_of_the_clean_gate_house_has_a_door_and_a_light(
    fixture_grid: GridFactory,
) -> None:
    for room in derive_rooms(fixture_grid(CLEAN)).rooms:
        assert room.doors
        assert room.lights


def test_exactly_one_room_of_the_defect_twin_has_neither(fixture_grid: GridFactory) -> None:
    """A count and a shape, never a cell: what step 8's sealed and unlit checks will find."""
    dark = [room for room in derive_rooms(fixture_grid(DEFECTS)).rooms if not room.doors]

    assert len(dark) == 1
    assert not dark[0].lights


def test_the_twins_report_the_same_storeys(fixture_grid: GridFactory) -> None:
    def storeys(name: str) -> list[tuple[int, int, int]]:
        return [
            (storey.floor_y, storey.cut_y, storey.standing)
            for storey in derive_rooms(fixture_grid(name)).storeys
        ]

    assert storeys(CLEAN) == storeys(DEFECTS)
