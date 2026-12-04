"""What the shared `reserve` arithmetic guarantees, said without going through any technique.

Five techniques read this module and each of them is tested where its siblings are. What is here
is the module's own promises, stated against arithmetic worked out afresh rather than against the
code that does the work: the stretches a run is cut into, the ground a bay shadows, and the one
invariant the gate cottage's byte checksum rests on, that a ring with nothing reserved is the
ring `walls` would have laid, cell for cell and draw for draw.

The table for one bay is the old two-run function's own answers, kept as data. It cut a band into
the run before the bay and the run after it, and this module has to keep doing exactly that or
every blueprint written against the old spelling moves.
"""

import random
from typing import Final

import pytest

from baumeister.api.errors import ApiError
from baumeister.api.massing import floor, walls
from baumeister.api.materials import MaterialSet, Role
from baumeister.api.region import Direction, Region
from baumeister.api.techniques import bays
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry

SHELL: Final = Region.sized((0, 0, 0), width=13, height=5, length=9)
SOUTH_BAND: Final = Region.corners((0, 1, 8), (12, 2, 8))
WEST_BAND: Final = Region.corners((0, 1, 0), (0, 2, 8))
MOTTLED: Final = MaterialSet.of(
    [("cobblestone", 3), ("mossy_cobblestone", 1)], trim="cobblestone_slab"
)
SEED: Final = 1


class Wrong(ApiError):
    """A refusal raised by a caller of this module, so the module's own error is never one."""


def built(seed: int = SEED) -> tuple[Grid, BuildContext]:
    grid = Grid()
    return grid, BuildContext(grid, random.Random(seed), default_registry())


def drawn(grid: Grid) -> list[tuple[Cell, str]]:
    return [(Cell(event.x, event.y, event.z), str(event.state)) for event in grid.events]


def test_one_bay_several_or_none_all_arrive_as_a_tuple() -> None:
    bay = Region.corners((5, 1, 8), (7, 2, 8))
    other = Region.corners((1, 1, 8), (2, 2, 8))

    assert bays.bays(None) == ()
    assert bays.bays(bay) == (bay,)
    assert bays.bays([bay, other]) == (bay, other)
    assert bays.bays((bay,)) == bays.bays(bay)


ONE_BAY: Final = (
    ((0, 12), (5, 7), ((0, 4), (8, 12))),
    ((0, 12), (0, 2), ((3, 12),)),
    ((0, 12), (10, 12), ((0, 9),)),
    ((0, 12), (0, 12), ()),
    ((0, 12), (-4, -1), ((0, 12),)),
    ((0, 12), (6, 20), ((0, 5),)),
)
"""The answers the old two-run function gave for a band and one bay: the run before it, the run
after it, both, or neither."""


@pytest.mark.parametrize(("span", "bay", "expected"), ONE_BAY, ids=lambda value: str(value))
def test_one_bay_cuts_a_run_the_way_the_old_two_run_arithmetic_did(
    span: tuple[int, int], bay: tuple[int, int], expected: tuple[tuple[int, int], ...]
) -> None:
    low, high = span
    reserved = (Region.corners((bay[0], 1, 8), (bay[1], 2, 8)),)

    assert bays.stretches(low, high, "x", reserved) == expected


def test_no_bay_at_all_leaves_the_whole_run() -> None:
    assert bays.stretches(0, 12, "x", ()) == ((0, 12),)


def test_two_touching_bays_make_one_cut_and_not_two() -> None:
    reserved = (
        Region.corners((4, 1, 8), (6, 2, 8)),
        Region.corners((7, 1, 8), (9, 2, 8)),
    )

    assert bays.stretches(0, 12, "x", reserved) == ((0, 3), (10, 12))


def test_two_overlapping_bays_make_one_cut_as_well() -> None:
    reserved = (
        Region.corners((4, 1, 8), (7, 2, 8)),
        Region.corners((6, 1, 8), (9, 2, 8)),
    )

    assert bays.stretches(0, 12, "x", reserved) == ((0, 3), (10, 12))


def test_two_bays_apart_leave_three_stretches() -> None:
    reserved = (
        Region.corners((3, 1, 8), (4, 2, 8)),
        Region.corners((8, 1, 8), (9, 2, 8)),
    )

    assert bays.stretches(0, 12, "x", reserved) == ((0, 2), (5, 7), (10, 12))


def test_a_run_along_z_is_cut_on_z() -> None:
    reserved = (Region.corners((0, 1, 3), (0, 2, 5)),)

    assert bays.stretches(0, 8, "z", reserved) == ((0, 2), (6, 8))


BAYS_IN_A_WALL: Final = (
    (Region.corners((5, 1, 0), (7, 2, 0)), (Direction.NORTH,)),
    (Region.corners((5, 1, 8), (7, 2, 8)), (Direction.SOUTH,)),
    (Region.corners((12, 1, 3), (12, 2, 5)), (Direction.EAST,)),
    (Region.corners((0, 1, 3), (0, 2, 5)), (Direction.WEST,)),
    (Region.corners((0, 1, 0), (0, 2, 0)), (Direction.NORTH, Direction.WEST)),
    (Region.corners((5, 1, 4), (7, 2, 4)), ()),
)
"""One bay per wall, one in the north-west corner standing in two, and one in mid air inside the
footprint standing in none."""


@pytest.mark.parametrize(("bay", "expected"), BAYS_IN_A_WALL, ids=lambda value: str(value))
def test_a_bay_names_the_walls_whose_plane_it_stands_in(
    bay: Region, expected: tuple[Direction, ...]
) -> None:
    assert bays.sides_of(SHELL, bay) == expected


def test_a_face_has_one_wall_to_answer_with_and_not_four() -> None:
    """A band one cell thick on z is its own wall, so a bay at its west end and nowhere near its
    plane stands in nothing rather than in a west wall the band does not have."""
    at_the_end = Region.corners((0, 1, 4), (0, 2, 4))

    assert bays.sides_of(SOUTH_BAND, Region.corners((5, 1, 8), (7, 2, 8))) == (
        Direction.NORTH,
        Direction.SOUTH,
    )
    assert bays.sides_of(SOUTH_BAND, at_the_end) == ()
    assert bays.sides_of(WEST_BAND, Region.corners((4, 1, 3), (4, 2, 5))) == ()


def test_a_bay_in_a_wall_is_let_through_and_one_in_none_is_refused_naming_both() -> None:
    inside = Region.corners((5, 1, 4), (7, 2, 4))

    bays.in_walls(SHELL, Region.corners((5, 1, 8), (7, 2, 8)), Wrong)
    with pytest.raises(Wrong) as caught:
        bays.in_walls(SHELL, inside, Wrong)

    message = str(caught.value)
    assert "not in any of these walls" in message
    assert str(inside.size) in message
    assert "z = 0" in message and "x = 12" in message


def test_a_face_refuses_a_bay_in_the_singular() -> None:
    with pytest.raises(Wrong) as caught:
        bays.in_walls(SOUTH_BAND, Region.corners((5, 1, 0), (7, 2, 0)), Wrong)

    assert "not in this wall" in str(caught.value)
    assert "the wall sits at z = 8" in str(caught.value)


def columns_out(bay: Region, side: Direction, plane: int, reach: int) -> set[tuple[int, int]]:
    """The columns in front of a bay, stepped outward the way the early cottage's author stepped:
    one step on `side` at a time, across the bay's own span along the wall."""
    dx, _, dz = side.step
    if dx:
        return {
            (plane + dx * step, position)
            for step in range(1, reach + 1)
            for position in range(bay.min.z, bay.max.z + 1)
        }
    return {
        (position, plane + dz * step)
        for step in range(1, reach + 1)
        for position in range(bay.min.x, bay.max.x + 1)
    }


@pytest.mark.parametrize(
    ("bay", "side", "plane"),
    [
        (Region.corners((5, 1, 0), (7, 2, 0)), Direction.NORTH, SHELL.min.z),
        (Region.corners((5, 1, 8), (7, 2, 8)), Direction.SOUTH, SHELL.max.z),
        (Region.corners((12, 1, 3), (12, 2, 5)), Direction.EAST, SHELL.max.x),
        (Region.corners((0, 1, 3), (0, 2, 5)), Direction.WEST, SHELL.min.x),
    ],
    ids=str,
)
@pytest.mark.parametrize("reach", [1, 2, 3])
def test_a_bay_shadows_the_ground_outward_of_the_wall_it_stands_in(
    bay: Region, side: Direction, plane: int, reach: int
) -> None:
    assert bays.shadow(SHELL, (bay,), reach) == columns_out(bay, side, plane, reach)


def test_a_bay_in_a_corner_shadows_both_ways() -> None:
    bay = Region.corners((0, 1, 0), (0, 2, 0))

    shadowed = bays.shadow(SHELL, (bay,), 2)

    assert shadowed == columns_out(bay, Direction.NORTH, SHELL.min.z, 2) | columns_out(
        bay, Direction.WEST, SHELL.min.x, 2
    )


def test_no_bays_shadow_nothing() -> None:
    assert bays.shadow(SHELL, (), 3) == frozenset()


@pytest.mark.parametrize("wide", [1, 2, 3])
@pytest.mark.parametrize("role", [Role.PRIMARY, Role.TRIM], ids=str)
def test_a_ring_with_nothing_reserved_is_the_ring_walls_would_have_laid(
    wide: int, role: Role
) -> None:
    """The invariant the gate cottage's checksum rests on: same cells, same order, same draws."""
    theirs, their_b = built()
    ours, our_b = built()
    band = Region.corners(
        (SHELL.min.x - wide, SHELL.min.y, SHELL.min.z - wide),
        (SHELL.max.x + wide, SHELL.min.y, SHELL.max.z + wide),
    )

    walls(their_b, band, MOTTLED, thickness=wide, role=role)
    bays.ring(our_b, SHELL, wide, SHELL.min.y, MOTTLED, role, frozenset())

    assert drawn(ours) == drawn(theirs)


def test_a_ring_leaves_out_every_shadowed_column_and_draws_no_pick_for_it() -> None:
    bay = Region.corners((5, 1, 8), (7, 2, 8))
    full, full_b = built()
    notched, notched_b = built()
    shadowed = bays.shadow(SHELL, (bay,), 2)

    bays.ring(full_b, SHELL, 2, SHELL.min.y, MOTTLED, Role.PRIMARY, frozenset())
    bays.ring(notched_b, SHELL, 2, SHELL.min.y, MOTTLED, Role.PRIMARY, shadowed)

    kept = {cell for cell, _ in drawn(full)} - {Cell(x, SHELL.min.y, z) for x, z in shadowed}
    assert {cell for cell, _ in drawn(notched)} == kept
    assert len(drawn(notched)) == len(kept)


def test_a_course_with_nothing_reserved_is_the_course_floor_would_have_laid() -> None:
    strip = Region.corners((5, 0, 9), (7, 0, 10))
    theirs, their_b = built()
    ours, our_b = built()

    floor(their_b, strip, MOTTLED, role=Role.TRIM)
    bays.course(our_b, strip, MOTTLED, Role.TRIM, frozenset())

    assert drawn(ours) == drawn(theirs)


def test_a_course_leaves_out_every_shadowed_column() -> None:
    strip = Region.corners((5, 0, 9), (7, 0, 10))
    grid, b = built()

    bays.course(b, strip, MOTTLED, Role.TRIM, frozenset({(6, 9), (6, 10)}))

    assert {cell.x for cell, _ in drawn(grid)} == {5, 7}


def test_a_stretch_says_which_bay_it_borders_and_which_side_it_is_on() -> None:
    left = Region.corners((3, 1, 8), (4, 2, 8))
    right = Region.corners((8, 1, 8), (9, 2, 8))

    assert bays.beside("x", 0, 2, (left, right)) == f", west of the bay {left.size} at (3, 1, 8)"
    assert bays.beside("x", 10, 12, (left, right)) == f", east of the bay {right.size} at (8, 1, 8)"
    assert bays.beside("z", 0, 2, (Region.corners((0, 1, 3), (0, 2, 5)),)).startswith(", north of")
    assert bays.beside("x", 0, 2, ()) == ""
