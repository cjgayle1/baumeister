"""Each of the nine, stated as the one grid that fails it and the near miss that does not.

`tests/test_rooms.py`'s shape: a builder per case, a property asserted across the table. The pairs
matter as much as the table. A check that fires on everything is worse than no check at all, so
every broken grid has a sound twin one cell away from it, and the twin must report clean.

Five of the nine get no positive case from the P2 twins (A4), which is why they get one here:
unsupported doors, unreachable levels, off-palette blocks, roof coverage, and flat walls as a
defect rather than as the P2 house's true positive.

Grids here are hand-built and not finalized, because lint judges shape and the finalizer only
recomputes connection states. Coordinates are the grid's own; every coordinate lint reports back
is build space, which is what `test_a_finding_points_at_the_cell_it_is_about` checks.
"""

from collections.abc import Callable

import pytest

from baumeister.block import BlockState
from baumeister.grid import AIR, Cell, Grid
from baumeister.lint import FLAT_WALL_RUN, CheckName, FaceKind, lint_build

GridBuilder = Callable[[], Grid]

STONE = BlockState("stone")
PLANKS = BlockState("oak_planks")
LANTERN = BlockState("lantern")
STAIRS = BlockState.parse("oak_stairs[facing=south]")
LADDER = BlockState.parse("ladder[facing=south]")
OFF_TIER = BlockState("diamond_block")
DOOR_LOWER = BlockState.parse("oak_door[half=lower,facing=west]")
DOOR_UPPER = BlockState.parse("oak_door[half=upper,facing=west]")

SIDE = 6
"""The far corner of a 7x7 plan, so the interior is 5x5 and comfortably past ROOM_MIN_CELLS."""

LONG = 14
"""The far corner of a 15-wide plan: longer than FLAT_WALL_RUN, so a blank side is a finding."""

STOREY = 4
MIDDLE = 3
HOLE = (2, 2)
CLIMB = (3, 2)

SIDES = ("north", "east", "south", "west")
"""What a finding names first, in the words the check itself uses."""


def storey(grid: Grid, east: int, south: int, floor: int) -> None:
    """One floor, its wall ring and the lantern that lights it."""
    grid.fill(0, floor, 0, east, floor, south, PLANKS)
    for y in range(floor + 1, floor + STOREY):
        grid.fill(0, y, 0, east, y, 0, STONE)
        grid.fill(0, y, south, east, y, south, STONE)
        grid.fill(0, y, 0, 0, y, south, STONE)
        grid.fill(east, y, 0, east, y, south, STONE)
    grid.set_block(MIDDLE, floor + STOREY - 1, MIDDLE, LANTERN)


def door(grid: Grid, south: int, floor: int, *, ground: bool = True) -> None:
    """A door in the west wall, with the step outside it that a person lands on.

    West rather than north, so the long sides of a long box stay blank and the flat-wall case
    is about the wall rather than about the doorway.
    """
    grid.set_block(0, floor + 1, south // 2, DOOR_LOWER)
    grid.set_block(0, floor + 2, south // 2, DOOR_UPPER)
    if ground:
        grid.set_block(-1, floor, south // 2, PLANKS)


def box(
    *,
    east: int = SIDE,
    south: int = SIDE,
    lit: bool = True,
    doored: bool = True,
    ground: bool = True,
) -> Grid:
    """A floor, a wall ring, a lid, a door and a lantern: the plainest thing lint calls clean."""
    grid = Grid()
    storey(grid, east, south, 0)
    grid.fill(0, STOREY, 0, east, STOREY, south, PLANKS)
    if doored:
        door(grid, south, 0, ground=ground)
    if not lit:
        grid.set_block(MIDDLE, STOREY - 1, MIDDLE, AIR)
    return grid


def stacked() -> Grid:
    """Two boxes stacked and a lid, with no door on either of them yet."""
    grid = Grid()
    storey(grid, SIDE, SIDE, 0)
    storey(grid, SIDE, SIDE, STOREY)
    grid.fill(0, STOREY * 2, 0, SIDE, STOREY * 2, SIDE, PLANKS)
    return grid


def two_storeys() -> Grid:
    """Two boxes stacked, a door on each, and no way up between them."""
    grid = stacked()
    door(grid, SIDE, 0)
    door(grid, SIDE, STOREY)
    return grid


def stairwell(grid: Grid, column: tuple[int, int], *, climber: BlockState = STAIRS) -> None:
    """A hole in the upper floor with something beside it that climbs to the hole."""
    grid.set_block(column[0], STOREY, column[1], AIR)
    for y in range(1, STOREY):
        grid.set_block(CLIMB[0], y, CLIMB[1], climber)


def detached() -> Grid:
    """One block over the roof, touching nothing: the only thing floating blocks is about."""
    grid = box()
    grid.set_block(MIDDLE, STOREY * 2, MIDDLE, STONE)
    return grid


def grounded() -> Grid:
    """The same block, one course lower, standing on the lid it used to float over."""
    grid = box()
    grid.set_block(MIDDLE, STOREY + 1, MIDDLE, STONE)
    return grid


def holed() -> Grid:
    """A stairwell that climbs, and a second hole somewhere else that nothing does."""
    grid = two_storeys()
    stairwell(grid, CLIMB)
    grid.set_block(SIDE - 1, STOREY, SIDE - 1, AIR)
    return grid


def climbed() -> Grid:
    """The stairwell alone: an opening a flight reaches, which is not a hole."""
    grid = two_storeys()
    stairwell(grid, CLIMB)
    return grid


def laddered() -> Grid:
    """The same stairwell with a ladder instead of a flight (CLIMBER_NAMES)."""
    grid = two_storeys()
    stairwell(grid, CLIMB, climber=LADDER)
    return grid


def loft() -> Grid:
    """Two storeys, a door downstairs only, and an open stairwell up to the loft.

    The upper room has no door on its boundary and is reached through the hole in its own floor.
    This is the early cottage's shape and the false alarm sealed rooms used to fire on it.
    """
    grid = stacked()
    door(grid, SIDE, 0)
    stairwell(grid, CLIMB)
    return grid


def cellar() -> Grid:
    """The same two storeys with the only door upstairs, so the lower room is reached only
    through the opening in the floor above it.

    The hole is beside the flight rather than over it, which is what a hatch down into a cellar
    looks like: the opening sits over the lower room's own air and not over its stair column.
    """
    grid = stacked()
    door(grid, SIDE, STOREY)
    stairwell(grid, HOLE)
    return grid


def sealed_upstairs() -> Grid:
    """Two storeys with no opening at all between them: nothing to fall through, no way up."""
    return two_storeys()


def stepless_door() -> Grid:
    """A door with the ground outside it taken away."""
    return box(ground=False)


def dark() -> Grid:
    return box(lit=False)


def shut() -> Grid:
    return box(doored=False)


def off_palette() -> Grid:
    """One block in neither listed tier, standing on the floor like any other."""
    grid = box()
    grid.set_block(2, 1, 2, OFF_TIER)
    return grid


def on_palette() -> Grid:
    grid = box()
    grid.set_block(2, 1, 2, STONE)
    return grid


def open_to_the_sky() -> Grid:
    """One lid cell taken out, so one column of the room has nothing over it anywhere.

    Not the column the lantern hangs in: a lantern is a placed cell and would roof its own
    column, which is the near miss this case would otherwise become by accident.
    """
    grid = box()
    grid.set_block(HOLE[0], STOREY, HOLE[1], AIR)
    return grid


def blank() -> Grid:
    """A long box: two sides longer than FLAT_WALL_RUN with nothing to break them up."""
    return box(east=LONG)


def relieved() -> Grid:
    """The same box with one buttress on each long side, which is all relief takes."""
    grid = box(east=LONG)
    for y in range(1, STOREY):
        grid.set_block(LONG // 2, y, -1, STONE)
        grid.set_block(LONG // 2, y, SIDE + 1, STONE)
    return grid


CASES: tuple[tuple[CheckName, GridBuilder, GridBuilder], ...] = (
    (CheckName.FLOATING_BLOCKS, detached, grounded),
    (CheckName.FLOOR_GAPS, holed, climbed),
    (CheckName.UNSUPPORTED_DOORS, stepless_door, box),
    (CheckName.UNREACHABLE_LEVELS, sealed_upstairs, climbed),
    (CheckName.UNLIT_ROOMS, dark, box),
    (CheckName.SEALED_ROOMS, shut, box),
    (CheckName.SEALED_ROOMS, shut, loft),
    (CheckName.SEALED_ROOMS, shut, cellar),
    (CheckName.OFF_PALETTE_BLOCKS, off_palette, on_palette),
    (CheckName.ROOF_COVERAGE, open_to_the_sky, box),
    (CheckName.FLAT_WALLS, blank, relieved),
)

IDS = tuple(f"{name}-{sound.__name__}" for name, _, sound in CASES)
"""Named for the sound twin as well as the check: sealed rooms has three twins, one per way in."""


@pytest.mark.parametrize(("name", "broken", "sound"), CASES, ids=IDS)
def test_a_broken_grid_fails_its_own_check_and_no_other(
    name: CheckName, broken: GridBuilder, sound: GridBuilder
) -> None:
    """Exactly one check, because a check that also fires on the next thing is not a check."""
    report = lint_build(broken())

    assert report.check(name).count > 0
    assert [check.name for check in report.checks if not check.clean] == [name]
    assert sound is not None


@pytest.mark.parametrize(("name", "broken", "sound"), CASES, ids=IDS)
def test_the_near_miss_of_every_check_reports_clean(
    name: CheckName, broken: GridBuilder, sound: GridBuilder
) -> None:
    report = lint_build(sound())

    assert report.check(name).clean
    assert broken is not None


@pytest.mark.parametrize(("name", "broken", "sound"), CASES, ids=IDS)
def test_every_finding_points_inside_the_build(
    name: CheckName, broken: GridBuilder, sound: GridBuilder
) -> None:
    """Build space, so zero is the build's minimum corner and nothing is ever negative."""
    grid = broken()
    frame = grid.bounds()
    assert frame is not None
    width, height, length = frame.size

    for finding in lint_build(grid).check(name).first:
        assert 0 <= finding.cell.x < width
        assert 0 <= finding.cell.y < height
        assert 0 <= finding.cell.z < length
        assert finding.detail
    assert sound is not None


def test_a_room_reached_only_by_a_floor_opening_is_not_sealed() -> None:
    """Both ways in, and nothing else fires: a loft over the stairwell and a cellar under it."""
    for grid in (loft(), cellar()):
        assert lint_build(grid).findings == 0


def test_a_ladder_climbs_a_stairwell_the_same_way_a_flight_does() -> None:
    """`ladder` has no ShapeFamily of its own, so CLIMBER_NAMES is the whole rule."""
    report = lint_build(laddered())

    assert report.check(CheckName.FLOOR_GAPS).clean
    assert report.check(CheckName.UNREACHABLE_LEVELS).clean


def test_a_report_always_carries_all_nine_checks_in_order() -> None:
    for grid in (Grid(), box(), detached()):
        assert [check.name for check in lint_build(grid).checks] == list(CheckName)


def test_an_empty_grid_is_an_answer_and_not_an_error() -> None:
    report = lint_build(Grid())

    assert report.clean == len(CheckName)
    assert report.findings == 0
    assert report.raw is None


def test_a_build_with_no_enclosed_air_reports_every_check_at_zero() -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 4, 4, 4, STONE)

    assert lint_build(grid).findings == 0


def test_every_check_carries_a_unit_of_its_own() -> None:
    for check in lint_build(box()).checks:
        assert check.unit


def test_the_location_limit_caps_what_a_check_keeps_and_zero_keeps_every_one() -> None:
    grid = box()
    for cell in range(12):
        grid.set_block(cell, STOREY * 2, 0, OFF_TIER)

    capped = lint_build(grid, locations=3).check(CheckName.OFF_PALETTE_BLOCKS)
    every = lint_build(grid, locations=0).check(CheckName.OFF_PALETTE_BLOCKS)

    assert len(capped.first) == 3
    assert len(every.first) == every.count == 12


def test_a_finding_reads_as_a_phrase_a_person_can_act_on() -> None:
    report = lint_build(detached())

    assert report.check(CheckName.FLOATING_BLOCKS).first[0].detail == "1 cell"


def test_a_door_between_two_rooms_is_judged_once() -> None:
    """`Room.doors` holds a shared door twice, because it is in both rooms."""
    grid = box(east=LONG, ground=False)
    grid.fill(7, 1, 1, 7, STOREY - 1, SIDE - 1, STONE)
    grid.set_block(7, 1, MIDDLE, DOOR_LOWER)
    grid.set_block(7, 2, MIDDLE, DOOR_UPPER)

    report = lint_build(grid)

    assert report.check(CheckName.UNSUPPORTED_DOORS).count == 1
    assert len(report.check(CheckName.UNSUPPORTED_DOORS).first) == 1


def test_lint_raises_nothing_over_a_grid_of_blocks_the_drop_never_heard_of() -> None:
    grid = box()
    grid.set_block(2, 1, 2, BlockState("not_a_block_in_any_drop"))

    assert lint_build(grid).check(CheckName.OFF_PALETTE_BLOCKS).count == 1


def test_the_lowest_storey_is_reachable_by_definition() -> None:
    assert lint_build(box()).check(CheckName.UNREACHABLE_LEVELS).clean


def test_a_cell_lint_names_is_the_cell_query_would_be_asked_about() -> None:
    """The one place the frame conversion could be wrong and still look plausible."""
    grid = detached()
    frame = grid.bounds()
    assert frame is not None
    finding = lint_build(grid).check(CheckName.FLOATING_BLOCKS).first[0]

    assert (
        Cell(
            finding.cell.x + frame.min.x, finding.cell.y + frame.min.y, finding.cell.z + frame.min.z
        )
        in grid
    )


TALL = 7
"""The ceiling of the loft case: high enough that the courses a room stands in hold roof cells."""

ROOF_COURSE = 5
"""A course inside the loft's own range, so the skin over it is a face the check reads."""


def tall(east: int = LONG) -> Grid:
    """One room whose ceiling is high enough for a roof course to fall inside its own storey."""
    grid = Grid()
    grid.fill(0, 0, 0, east, 0, SIDE, PLANKS)
    for y in range(1, TALL):
        grid.fill(0, y, 0, east, y, 0, STONE)
        grid.fill(0, y, SIDE, east, y, SIDE, STONE)
        grid.fill(0, y, 0, 0, y, SIDE, STONE)
        grid.fill(east, y, 0, east, y, SIDE, STONE)
    grid.fill(0, TALL, 0, east, TALL, SIDE, PLANKS)
    grid.set_block(MIDDLE, TALL - 1, MIDDLE, LANTERN)
    door(grid, SIDE, 0)
    return grid


def skinned() -> Grid:
    """A course of stairs hanging one cell north of the wall: a roof face, not a wall face."""
    grid = tall()
    for x in range(-1, LONG + 2):
        grid.set_block(x, ROOF_COURSE, -1, STAIRS)
    return grid


def terraced() -> Grid:
    """A solid mass standing off the south wall with air between: a fill face, not a wall face."""
    grid = box(east=LONG)
    grid.fill(0, 0, SIDE + 3, LONG, STOREY - 1, SIDE + 5, STONE)
    return grid


KINDS: tuple[tuple[str, GridBuilder, str], ...] = (
    ("wall", blank, "north wall face"),
    ("roof", skinned, "north roof face"),
    ("fill", terraced, "south fill face"),
)


@pytest.mark.parametrize(("kind", "builder", "named"), KINDS, ids=[row[0] for row in KINDS])
def test_a_flat_wall_finding_names_what_kind_of_face_it_found(
    kind: str, builder: GridBuilder, named: str
) -> None:
    """The gate author drove this check from twelve faces to clean without being able to tell a
    roof course from a wall. The kind is what makes a finding something to design against."""
    details = [
        finding.detail for finding in lint_build(builder()).check(CheckName.FLAT_WALLS).first
    ]

    assert any(detail.startswith(named) for detail in details), details
    assert kind in FaceKind


def test_a_weathered_skin_is_still_a_roof_face() -> None:
    """A real roof is a skin with moss set into it. The gate cottage's own eave course is twelve
    stairs and three moss blocks, and under an every-cell rule it read as fill, which is the one
    answer least useful to the author looking at it."""
    grid = skinned()
    frame = grid.bounds()
    assert frame is not None
    course = ROOF_COURSE - frame.min.y
    for x in (2, 6, 10):
        grid.set_block(x, ROOF_COURSE, -1, STONE)

    roof = [
        finding
        for finding in lint_build(grid).check(CheckName.FLAT_WALLS).first
        if finding.cell.y == course
    ]

    assert roof
    assert all(f"{FaceKind.ROOF} face" in finding.detail for finding in roof)


def test_a_roof_face_is_read_as_a_roof_even_with_room_air_behind_it() -> None:
    """Roof is asked before wall, because a skin over a knee wall has a room behind it and is
    still a skin."""
    grid = skinned()
    frame = grid.bounds()
    assert frame is not None
    course = ROOF_COURSE - frame.min.y

    findings = lint_build(grid).check(CheckName.FLAT_WALLS).first
    roof = [finding for finding in findings if finding.cell.y == course]

    assert roof
    assert all(f"{FaceKind.ROOF} face" in finding.detail for finding in roof)


def test_every_flat_wall_finding_names_its_side_its_kind_its_length_and_its_depth() -> None:
    """Four facts, because the author reading the report has none of them otherwise."""
    for finding in lint_build(blank()).check(CheckName.FLAT_WALLS).first:
        side, kind, _, length, _, _, _, depth = finding.detail.replace(",", "").split()
        assert side in SIDES
        assert kind in FaceKind
        assert int(length) > FLAT_WALL_RUN
        assert int(depth) >= 0
