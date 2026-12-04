"""What the three depth techniques guarantee about the grid they wrote.

The spread is the four faces of a 15 by 5 by 9 shell for `wall_relief`, both runs over the
flat-wall threshold, and three shells for `quoins` and `plinth`: a small one, the sheet's box and
one at negative coordinates. No property-testing library is installed and none is being added, so
a property here is a loop over that spread, as `tests/test_api_openings.py` states its own.

Two of these carry the step. The depth profile along a relieved face, read the way lint reads
it, first placed cell walking inward, has no run at one depth longer than the panel between two
bands; and the lint check itself is shown to fire on the plain shell and to fall silent after
`wall_relief` on all four faces, both halves asserted so the check is seen to fire before it is
seen to be answered. The lint package is read here and never changed.
"""

import random
from itertools import pairwise
from typing import Final, NamedTuple

import pytest

from baumeister.api.massing import hollow_box
from baumeister.api.materials import MaterialSet, Role
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.techniques.depth import BadRelief, plinth, quoins, wall_relief
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.lint import FLAT_WALL_RUN, CheckName, lint_build
from baumeister.registry import default_registry

LONG: Final = Region.sized((0, 0, 0), width=15, height=5, length=9)
"""Both runs over FLAT_WALL_RUN, so every side of the plain shell is a flat-wall finding."""

SMALL: Final = Region.sized((0, 0, 0), width=4, height=3, length=4)
BOX: Final = Region.sized((0, 0, 0), width=13, height=5, length=7)
NEGATIVE: Final = Region.corners((-9, -4, -12), (-3, -1, -6))
SHELLS: Final = (SMALL, BOX, NEGATIVE)

WALL: Final = "cobblestone"
STONE: Final = MaterialSet.of("stone_bricks")
PLAIN_FOOTING: Final = MaterialSet.of("cobblestone")
DRIPPED_FOOTING: Final = MaterialSet.of("cobblestone", trim="cobblestone_slab")
SEED: Final = 1


class Relief(NamedTuple):
    outset: int
    inset: int
    pitch: int
    width: int
    margin: int


RELIEFS: Final = (
    Relief(1, 0, 4, 1, 1),
    Relief(0, 1, 4, 1, 1),
    Relief(1, 1, 4, 1, 1),
    Relief(2, 0, 5, 2, 1),
    Relief(1, 0, 3, 1, 0),
)
"""The default pilasters, recessed panels alone, both at once, fat bands two deep, and a tight
pitch flush to the corners."""

assert LONG.width > FLAT_WALL_RUN and LONG.length > FLAT_WALL_RUN


class Built(NamedTuple):
    grid: Grid
    b: BuildContext
    prepared: int


def shelled(region: Region, seed: int = SEED) -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    hollow_box(b, region, WALL)
    return Built(grid, b, len(grid.events))


def written(place: Built) -> set[Cell]:
    return {Cell(event.x, event.y, event.z) for event in place.grid.events[place.prepared :]}


def along_of(outward: Direction) -> str:
    return "x" if outward in (Direction.NORTH, Direction.SOUTH) else "z"


def thin_of(outward: Direction) -> str:
    return "z" if along_of(outward) == "x" else "x"


def stepped(cell: Cell, outward: Direction, steps: int) -> Cell:
    dx, _, dz = outward.step
    return Cell(cell.x + dx * steps, cell.y, cell.z + dz * steps)


def profile(grid: Grid, face: Region, outward: Direction, y: int, outset: int) -> list[int]:
    """How far in the first placed cell is at every position along one course, walking inward
    from `outset` cells outside the face, which is the reading lint makes of a side."""
    axis = along_of(outward)
    low, high = (face.min.x, face.max.x) if axis == "x" else (face.min.z, face.max.z)
    depths: list[int] = []
    for position in range(low, high + 1):
        on_face = Cell(position, y, face.min.z) if axis == "x" else Cell(face.min.x, y, position)
        depth = 0
        while stepped(on_face, outward, outset - depth) not in grid:
            depth += 1
        depths.append(depth)
    return depths


def longest_run(depths: list[int]) -> int:
    longest = run = 1
    for first, second in pairwise(depths):
        run = run + 1 if first == second else 1
        longest = max(longest, run)
    return longest


@pytest.mark.parametrize("outward", HORIZONTAL, ids=str)
@pytest.mark.parametrize("relief", RELIEFS, ids=lambda relief: "-".join(map(str, relief)))
def test_a_relief_breaks_every_course_and_writes_at_its_depths_and_nowhere_else(
    outward: Direction, relief: Relief
) -> None:
    place = shelled(LONG)
    face = LONG.face(outward)
    axis, thin = along_of(outward), thin_of(outward)

    grown = wall_relief(place.b, face, WALL, outward=outward, **relief._asdict())

    bound = max(relief.width, relief.pitch - relief.width, relief.margin + relief.pitch // 2 + 1)
    for y in range(face.min.y, face.max.y + 1):
        depths = profile(place.grid, face, outward, y, relief.outset)
        assert longest_run(depths) <= bound, (y, depths)
        assert set(depths) <= {0, relief.outset + relief.inset}
        if relief.inset:
            assert relief.outset + relief.inset in depths
    plane = getattr(face.min, thin)
    dx, _, dz = outward.step
    step = dx if thin == "x" else dz
    reach = {plane + step * amount for amount in range(-relief.inset, relief.outset + 1)}
    for cell in written(place):
        assert getattr(face.min, axis) <= getattr(cell, axis) <= getattr(face.max, axis), cell
        assert face.min.y <= cell.y <= face.max.y, cell
        assert getattr(cell, thin) in reach, cell
    assert grown.min.y == face.min.y and grown.max.y == face.max.y
    assert getattr(grown.min, thin) == min(reach) and getattr(grown.max, thin) == max(reach)
    assert all(cell in grown for cell in written(place))


@pytest.mark.parametrize("outward", HORIZONTAL, ids=str)
def test_a_recessed_panel_keeps_a_one_block_wall_closed(outward: Direction) -> None:
    place = shelled(LONG)
    face = LONG.face(outward)
    axis = along_of(outward)

    wall_relief(place.b, face, WALL, outward=outward, outset=0, inset=1)

    for position in range(getattr(face.min, axis), getattr(face.max, axis) + 1):
        for y in range(face.min.y, face.max.y + 1):
            on_face = (
                Cell(position, y, face.min.z) if axis == "x" else Cell(face.min.x, y, position)
            )
            column = {on_face, stepped(on_face, outward, -1)}
            assert any(cell in place.grid for cell in column), on_face


def test_the_flat_wall_check_fires_on_the_plain_shell_and_falls_silent_after_relief() -> None:
    plain = shelled(LONG)
    relieved = shelled(LONG)
    for outward in HORIZONTAL:
        wall_relief(relieved.b, LONG.face(outward), WALL, outward=outward)

    before = lint_build(finalize(plain.grid), events=plain.grid.events)
    after = lint_build(finalize(relieved.grid), events=relieved.grid.events)

    assert before.check(CheckName.FLAT_WALLS).count == len(HORIZONTAL)
    assert after.check(CheckName.FLAT_WALLS).count == 0
    assert after.raw is not None and after.raw.raw == 0


def test_relief_bands_are_labelled_with_the_technique_and_not_raw() -> None:
    place = shelled(LONG)

    wall_relief(place.b, LONG.face(Direction.SOUTH), WALL, outward=Direction.SOUTH, inset=1)

    assert {event.label for event in place.grid.events[place.prepared :]} == {"wall_relief"}


@pytest.mark.parametrize(
    ("relief", "named"),
    [
        (Relief(0, 0, 4, 1, 1), "both zero"),
        (Relief(-1, 0, 4, 1, 1), "-1"),
        (Relief(1, -2, 4, 1, 1), "-2"),
        (Relief(1, 0, 1, 1, 1), "pitch is 1"),
        (Relief(1, 0, 4, 0, 1), "width is 0"),
        (Relief(1, 0, 4, 1, -1), "-1"),
        (Relief(1, 0, 4, 1, 8), "margin of 8"),
    ],
)
def test_a_relief_that_cannot_be_laid_out_is_refused_naming_the_value(
    relief: Relief, named: str
) -> None:
    place = shelled(LONG)

    with pytest.raises(BadRelief) as caught:
        wall_relief(
            place.b,
            LONG.face(Direction.SOUTH),
            WALL,
            outward=Direction.SOUTH,
            outset=relief.outset,
            inset=relief.inset,
            pitch=relief.pitch,
            width=relief.width,
            margin=relief.margin,
        )

    assert named in str(caught.value)


def test_a_relief_on_a_region_thick_on_the_outward_axis_is_refused_naming_the_size() -> None:
    place = shelled(LONG)

    with pytest.raises(BadRelief) as caught:
        wall_relief(place.b, LONG, WALL, outward=Direction.EAST)

    assert str(LONG.size) in str(caught.value)
    assert "thick on x" in str(caught.value)


def corners_of(region: Region) -> tuple[Cell, ...]:
    return tuple(
        Cell(upright.min.x, region.min.y, upright.min.z) for upright in region.corners_at()
    )


@pytest.mark.parametrize("region", SHELLS, ids=lambda region: str(region.size))
@pytest.mark.parametrize("reach", [1, 2])
def test_quoins_write_exactly_the_corner_and_its_reach_alternating_by_course(
    region: Region, reach: int
) -> None:
    if min(region.width, region.length) < 2 * reach + 2:
        pytest.skip("too narrow for the reach; the refusal case covers it")
    place = shelled(region)

    returned = quoins(place.b, region, STONE, reach=reach)

    cells = written(place)
    assert returned == region
    expected: set[Cell] = set()
    for course, y in enumerate(range(region.min.y, region.max.y + 1)):
        for corner in corners_of(region):
            at = Cell(corner.x, y, corner.z)
            toward_x = 1 if at.x == region.min.x else -1
            toward_z = 1 if at.z == region.min.z else -1
            own = {at}
            for step in range(1, reach + 1):
                if course % 2 == 0:
                    own.add(Cell(at.x + toward_x * step, y, at.z))
                else:
                    own.add(Cell(at.x, y, at.z + toward_z * step))
            assert len(own & cells) == reach + 1
            expected |= own
    assert cells == expected
    assert all(place.grid.get_block(*cell) == BlockState("stone_bricks") for cell in cells)


def test_quoins_are_labelled_with_the_technique() -> None:
    place = shelled(BOX)

    quoins(place.b, BOX, STONE)

    assert {event.label for event in place.grid.events[place.prepared :]} == {"quoins"}


def test_quoins_too_close_to_meet_are_refused_naming_the_sizes() -> None:
    place = shelled(SMALL)

    with pytest.raises(BadRelief) as caught:
        quoins(place.b, SMALL, STONE, reach=2)

    message = str(caught.value)
    assert "4 by 4" in message
    assert "6" in message


def test_a_quoin_with_no_reach_is_refused() -> None:
    place = shelled(BOX)

    with pytest.raises(BadRelief) as caught:
        quoins(place.b, BOX, STONE, reach=0)

    assert "reach is 0" in str(caught.value)


def ring_of(region: Region, wide: int, y: int) -> set[Cell]:
    """The Chebyshev ring of that width outside the footprint, at one course."""
    cells: set[Cell] = set()
    for x in range(region.min.x - wide, region.max.x + wide + 1):
        for z in range(region.min.z - wide, region.max.z + wide + 1):
            outside_x = max(region.min.x - x, x - region.max.x, 0)
            outside_z = max(region.min.z - z, z - region.max.z, 0)
            if 1 <= max(outside_x, outside_z) <= wide:
                cells.add(Cell(x, y, z))
    return cells


@pytest.mark.parametrize("region", SHELLS, ids=lambda region: str(region.size))
@pytest.mark.parametrize("courses", [1, 2, 3])
@pytest.mark.parametrize("footing", [PLAIN_FOOTING, DRIPPED_FOOTING], ids=["plain", "dripped"])
def test_a_plinth_is_one_ring_per_course_outside_the_footprint_with_a_drip_only_on_trim(
    region: Region, courses: int, footing: MaterialSet
) -> None:
    place = shelled(region)
    dripped = footing.declared(Role.TRIM)

    returned = plinth(place.b, region, footing, courses=courses)

    cells = written(place)
    expected: set[Cell] = set()
    for step in range(courses):
        expected |= ring_of(region, courses - step, region.min.y + step)
    drip = ring_of(region, 1, region.min.y + courses)
    if dripped:
        expected |= drip
    assert cells == expected
    for cell in cells:
        assert (
            cell.x < region.min.x
            or cell.x > region.max.x
            or cell.z < region.min.z
            or (cell.z > region.max.z)
        ), cell
    for cell in drip:
        if dripped:
            assert place.grid.get_block(*cell) == BlockState("cobblestone_slab")
        else:
            assert cell not in place.grid
    top = region.min.y + courses - (0 if dripped else 1)
    assert returned == Region.corners(
        (region.min.x - courses, region.min.y, region.min.z - courses),
        (region.max.x + courses, top, region.max.z + courses),
    )
    assert all(cell in returned for cell in cells)


def test_a_plinth_taller_than_the_walls_is_refused() -> None:
    place = shelled(SMALL)

    with pytest.raises(BadRelief) as caught:
        plinth(place.b, SMALL, PLAIN_FOOTING, courses=SMALL.height + 1)

    assert str(SMALL.height) in str(caught.value)


def test_a_plinth_with_no_courses_is_refused() -> None:
    place = shelled(SMALL)

    with pytest.raises(BadRelief) as caught:
        plinth(place.b, SMALL, PLAIN_FOOTING, courses=0)

    assert "courses is 0" in str(caught.value)


def test_a_plinth_writes_its_rings_under_its_own_name() -> None:
    """A ring with a notch cut out of it for a threshold is not a thing `walls` draws, so the
    plinth draws its own and its cells carry the name of what actually wrote them."""
    place = shelled(BOX)

    plinth(place.b, BOX, DRIPPED_FOOTING, courses=2)

    assert {event.label for event in place.grid.events[place.prepared :]} == {"plinth"}


def middle_bay(region: Region, outward: Direction) -> Region:
    """One position of a face, full height, reserved: the shape a doorway or an outshot mouth
    takes when the author hands it to a technique."""
    face = region.face(outward)
    axis = along_of(outward)
    low, high = (face.min.x, face.max.x) if axis == "x" else (face.min.z, face.max.z)
    middle = (low + high) // 2
    if axis == "x":
        return Region.corners((middle, face.min.y, face.min.z), (middle, face.max.y, face.max.z))
    return Region.corners((face.min.x, face.min.y, middle), (face.max.x, face.max.y, middle))


def test_a_relief_writes_nothing_at_a_bay_and_lays_out_each_stretch_on_its_own() -> None:
    place = shelled(LONG)
    face = LONG.face(Direction.SOUTH)
    bay = middle_bay(LONG, Direction.SOUTH)

    wall_relief(place.b, face, WALL, outward=Direction.SOUTH, reserve=bay)

    proud = {cell.x for cell in written(place) if cell.z == face.min.z + 1}
    assert proud == {1, 5, 9, 13}
    assert all(cell.x != bay.min.x for cell in written(place))


def test_the_flat_wall_check_still_falls_silent_with_a_bay_in_every_face() -> None:
    """The relief's whole job is answering that check, and a bay must not cost it the answer."""
    relieved = shelled(LONG)
    for outward in HORIZONTAL:
        wall_relief(
            relieved.b,
            LONG.face(outward),
            WALL,
            outward=outward,
            reserve=[middle_bay(LONG, outward)],
        )

    after = lint_build(finalize(relieved.grid), events=relieved.grid.events)

    assert after.check(CheckName.FLAT_WALLS).count == 0
    assert after.raw is not None and after.raw.raw == 0


def test_a_relief_whose_bay_leaves_a_stretch_with_no_band_is_refused_naming_the_stretch() -> None:
    place = shelled(LONG)
    face = LONG.face(Direction.SOUTH)
    bay = Region.corners((2, 0, 8), (14, 4, 8))

    with pytest.raises(BadRelief) as caught:
        wall_relief(place.b, face, WALL, outward=Direction.SOUTH, reserve=bay)

    message = str(caught.value)
    assert "2-cell run from x = 0 to 1" in message
    assert f"west of the bay {bay.size} at {tuple(bay.min)}" in message
    assert "grow the bay to the face's end" in message


TALL: Final = Region.sized((0, 0, 0), width=13, height=8, length=7)
"""Tall enough that a bay two courses deep leaves toothed courses above it and below it."""


def test_a_quoin_cell_inside_a_bay_is_left_out_and_the_teeth_carry_on_past_it() -> None:
    bay = Region.corners((0, 3, 1), (0, 4, 2))
    plain = shelled(TALL)
    reserved = shelled(TALL)

    quoins(plain.b, TALL, STONE, reach=2)
    quoins(reserved.b, TALL, STONE, reach=2, reserve=[bay])

    inside = {cell for cell in written(plain) if cell in bay}
    assert inside
    assert written(reserved) == written(plain) - inside
    assert Cell(0, 1, 1) in written(reserved)
    assert Cell(0, 5, 1) in written(reserved)


DOOR_BAY: Final = Region.corners((5, 0, 6), (7, 1, 6))
"""A threshold in the sheet box's south wall, which is the bay the gate author cut by hand."""


def shadow_of(region: Region, bay: Region, reach: int) -> set[tuple[int, int]]:
    """The columns in front of a bay in a south wall, counted out from the wall's own plane."""
    return {
        (x, region.max.z + step)
        for x in range(bay.min.x, bay.max.x + 1)
        for step in range(1, reach + 1)
    }


@pytest.mark.parametrize("courses", [1, 2, 3])
def test_a_plinth_stops_at_a_reserved_threshold_on_every_ring_and_on_the_drip(
    courses: int,
) -> None:
    place = shelled(BOX)
    shadowed = shadow_of(BOX, DOOR_BAY, courses)

    plinth(place.b, BOX, DRIPPED_FOOTING, courses=courses, reserve=DOOR_BAY)

    expected: set[Cell] = set()
    for step in range(courses):
        expected |= ring_of(BOX, courses - step, BOX.min.y + step)
    expected |= ring_of(BOX, 1, BOX.min.y + courses)
    expected = {cell for cell in expected if (cell.x, cell.z) not in shadowed}
    assert written(place) == expected
    assert expected & {Cell(x, BOX.min.y, z) for x, z in shadowed} == set()
    assert {event.label for event in place.grid.events[place.prepared :]} == {"plinth"}


def test_a_plinth_with_no_bay_writes_what_it_always_wrote() -> None:
    """The invariant the gate cottage rests on, at the level of the technique."""
    plain = shelled(BOX)
    reserved = shelled(BOX)

    plinth(plain.b, BOX, DRIPPED_FOOTING, courses=2)
    plinth(reserved.b, BOX, DRIPPED_FOOTING, courses=2, reserve=None)

    assert written(reserved) == written(plain)
    assert written(plain) == ring_of(BOX, 2, 0) | ring_of(BOX, 1, 1) | ring_of(BOX, 1, 2)


ELSEWHERE: Final = Region.corners((5, 1, 3), (7, 2, 3))
"""A bay standing in none of the box's four walls: inside the footprint, in mid air."""


def refused_wording(caught: pytest.ExceptionInfo[BadRelief]) -> None:
    message = str(caught.value)
    assert "is not in" in message
    assert str(ELSEWHERE.size) in message
    assert "reserve the opening's own cells in the wall being dressed" in message


def test_quoins_refuse_a_bay_in_none_of_the_walls() -> None:
    place = shelled(BOX)

    with pytest.raises(BadRelief) as caught:
        quoins(place.b, BOX, STONE, reserve=ELSEWHERE)

    refused_wording(caught)
    assert written(place) == set()


def test_a_plinth_refuses_a_bay_in_none_of_the_walls() -> None:
    place = shelled(BOX)

    with pytest.raises(BadRelief) as caught:
        plinth(place.b, BOX, PLAIN_FOOTING, reserve=ELSEWHERE)

    refused_wording(caught)
    assert written(place) == set()


def test_a_relief_refuses_a_bay_that_is_not_in_the_face() -> None:
    place = shelled(BOX)

    with pytest.raises(BadRelief) as caught:
        wall_relief(
            place.b, BOX.face(Direction.SOUTH), WALL, outward=Direction.SOUTH, reserve=ELSEWHERE
        )

    refused_wording(caught)
    assert written(place) == set()
