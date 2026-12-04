"""Every shape of `StairBlock.getStairsShape` for both halves and all four facings, the half
mismatch, the blocked corner, and a fence that waits on a stair's finalized shape."""

import pytest

from baumeister.finalize import Side, finalize
from baumeister.grid import Cell
from fixtures.structures import built

STAIR = "oak_stairs"
ORIGIN: tuple[int, int, int] = (5, 0, 5)
HERE = Cell(*ORIGIN)
HALVES = ("bottom", "top")


def at(cell: Cell, side: Side) -> tuple[int, int, int]:
    return (cell.x + side.dx, cell.y, cell.z + side.dz)


def stair(facing: Side, half: str, name: str = STAIR) -> str:
    return f"{name}[facing={facing.value},half={half}]"


def shape(cells: dict[tuple[int, int, int], str]) -> str | None:
    return finalize(built(cells)).get_block(*HERE).get("shape")


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("half", HALVES)
def test_a_lone_stair_is_straight(facing: Side, half: str) -> None:
    assert shape({ORIGIN: stair(facing, half)}) == "straight"


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("half", HALVES)
def test_a_stair_behind_turned_left_makes_an_outer_left_corner(facing: Side, half: str) -> None:
    cells = {
        ORIGIN: stair(facing, half),
        at(HERE, facing): stair(facing.counter_clockwise, half),
    }

    assert shape(cells) == "outer_left"


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("half", HALVES)
def test_a_stair_behind_turned_right_makes_an_outer_right_corner(facing: Side, half: str) -> None:
    cells = {ORIGIN: stair(facing, half), at(HERE, facing): stair(facing.clockwise, half)}

    assert shape(cells) == "outer_right"


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("half", HALVES)
def test_a_stair_in_front_turned_left_makes_an_inner_left_corner(facing: Side, half: str) -> None:
    cells = {
        ORIGIN: stair(facing, half),
        at(HERE, facing.opposite): stair(facing.counter_clockwise, half),
    }

    assert shape(cells) == "inner_left"


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("half", HALVES)
def test_a_stair_in_front_turned_right_makes_an_inner_right_corner(facing: Side, half: str) -> None:
    cells = {
        ORIGIN: stair(facing, half),
        at(HERE, facing.opposite): stair(facing.clockwise, half),
    }

    assert shape(cells) == "inner_right"


def test_the_back_wins_over_the_front() -> None:
    cells = {
        ORIGIN: stair(Side.NORTH, "bottom"),
        at(HERE, Side.NORTH): stair(Side.WEST, "bottom"),
        at(HERE, Side.SOUTH): stair(Side.EAST, "bottom"),
    }

    assert shape(cells) == "outer_left"


def test_a_stair_facing_the_same_axis_does_not_turn_it() -> None:
    assert (
        shape(
            {
                ORIGIN: stair(Side.NORTH, "bottom"),
                at(HERE, Side.NORTH): stair(Side.SOUTH, "bottom"),
            }
        )
        == "straight"
    )


@pytest.mark.parametrize("half", HALVES)
def test_a_neighbour_of_the_other_half_does_not_turn_it(half: str) -> None:
    other = "top" if half == "bottom" else "bottom"
    cells = {
        ORIGIN: stair(Side.NORTH, half),
        at(HERE, Side.NORTH): stair(Side.WEST, other),
        at(HERE, Side.SOUTH): stair(Side.EAST, other),
    }

    assert shape(cells) == "straight"


def test_an_outer_corner_is_blocked_by_a_matching_stair_on_the_deciding_side() -> None:
    cells = {
        ORIGIN: stair(Side.NORTH, "bottom"),
        at(HERE, Side.NORTH): stair(Side.WEST, "bottom"),
        at(HERE, Side.EAST): stair(Side.NORTH, "bottom"),
    }

    assert shape(cells) == "straight"


def test_an_inner_corner_is_blocked_by_a_matching_stair_on_the_deciding_side() -> None:
    cells = {
        ORIGIN: stair(Side.NORTH, "bottom"),
        at(HERE, Side.SOUTH): stair(Side.WEST, "bottom"),
        at(HERE, Side.WEST): stair(Side.NORTH, "bottom"),
    }

    assert shape(cells) == "straight"


def test_a_blocker_of_the_other_half_does_not_block() -> None:
    cells = {
        ORIGIN: stair(Side.NORTH, "bottom"),
        at(HERE, Side.NORTH): stair(Side.WEST, "bottom"),
        at(HERE, Side.EAST): stair(Side.NORTH, "top"),
    }

    assert shape(cells) == "outer_left"


def test_any_stair_block_counts() -> None:
    cells = {
        ORIGIN: stair(Side.NORTH, "bottom"),
        at(HERE, Side.NORTH): stair(Side.WEST, "bottom", name="stone_brick_stairs"),
    }

    assert shape(cells) == "outer_left"


def test_a_claimed_shape_on_a_lone_stair_is_overridden() -> None:
    assert shape({ORIGIN: f"{STAIR}[shape=inner_left]"}) == "straight"


def test_a_fence_waits_for_the_stair_beside_it_to_turn() -> None:
    cells = {
        at(HERE, Side.WEST): "oak_fence",
        ORIGIN: stair(Side.NORTH, "bottom"),
        at(HERE, Side.SOUTH): stair(Side.WEST, "bottom"),
    }

    grid = finalize(built(cells))

    assert grid.get_block(*HERE).get("shape") == "inner_left"
    assert grid.get_block(*at(HERE, Side.WEST)).get("east") == "true"
