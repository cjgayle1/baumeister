"""Every branch of `DoorBlock.getHinge` for all four facings, the tie (DV3), the upper half copied
from the lower (DV2), and a door half without its partner (P7)."""

import pytest

from baumeister.finalize import DoorHalfMissing, Side, finalize
from baumeister.grid import Cell, Grid
from fixtures.structures import built

DOOR = "oak_door"
ORIGIN: tuple[int, int, int] = (5, 0, 5)
HERE = Cell(*ORIGIN)


def at(side: Side, dy: int = 0) -> tuple[int, int, int]:
    return (HERE.x + side.dx, HERE.y + dy, HERE.z + side.dz)


def door(
    cells: dict[tuple[int, int, int], str],
    where: tuple[int, int, int],
    facing: Side,
    hinge: str = "left",
    name: str = DOOR,
) -> None:
    x, y, z = where
    cells[(x, y, z)] = f"{name}[facing={facing.value},half=lower,hinge={hinge}]"
    cells[(x, y + 1, z)] = f"{name}[facing={facing.value},half=upper,hinge={hinge}]"


def hinge_of(cells: dict[tuple[int, int, int], str]) -> tuple[str | None, str | None]:
    grid = finalize(built(cells))
    return grid.get_block(*HERE).get("hinge"), grid.get_block(HERE.x, 1, HERE.z).get("hinge")


def with_door(facing: Side, hinge: str) -> dict[tuple[int, int, int], str]:
    cells: dict[tuple[int, int, int], str] = {}
    door(cells, ORIGIN, facing, hinge)
    return cells


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("hinge", ["left", "right"])
def test_a_lone_door_keeps_the_hinge_it_was_written_with(facing: Side, hinge: str) -> None:
    assert hinge_of(with_door(facing, hinge)) == (hinge, hinge)


@pytest.mark.parametrize("facing", list(Side))
def test_solids_on_the_left_at_both_heights_hinge_it_left(facing: Side) -> None:
    cells = with_door(facing, "right")
    cells[at(facing.counter_clockwise)] = "stone"
    cells[at(facing.counter_clockwise, 1)] = "stone"

    assert hinge_of(cells) == ("left", "left")


@pytest.mark.parametrize("facing", list(Side))
def test_one_solid_on_the_left_hinges_it_left(facing: Side) -> None:
    cells = with_door(facing, "right")
    cells[at(facing.counter_clockwise, 1)] = "stone"

    assert hinge_of(cells) == ("left", "left")


@pytest.mark.parametrize("facing", list(Side))
def test_solids_on_the_right_hinge_it_right(facing: Side) -> None:
    cells = with_door(facing, "left")
    cells[at(facing.clockwise)] = "stone"
    cells[at(facing.clockwise, 1)] = "stone"

    assert hinge_of(cells) == ("right", "right")


@pytest.mark.parametrize("facing", list(Side))
def test_one_solid_on_the_right_lower_only_hinges_it_right(facing: Side) -> None:
    cells = with_door(facing, "left")
    cells[at(facing.clockwise)] = "stone"

    assert hinge_of(cells) == ("right", "right")


@pytest.mark.parametrize("facing", list(Side))
@pytest.mark.parametrize("hinge", ["left", "right"])
def test_balanced_solids_keep_the_written_hinge(facing: Side, hinge: str) -> None:
    cells = with_door(facing, hinge)
    cells[at(facing.counter_clockwise)] = "stone"
    cells[at(facing.clockwise, 1)] = "stone"

    assert hinge_of(cells) == (hinge, hinge)


def test_a_block_that_is_not_a_full_cube_does_not_count() -> None:
    cells = with_door(Side.NORTH, "left")
    cells[at(Side.EAST)] = "oak_slab[type=bottom]"
    cells[at(Side.EAST, 1)] = "glass_pane"

    assert hinge_of(cells) == ("left", "left")


@pytest.mark.parametrize("facing", list(Side))
def test_a_door_on_the_left_hinges_it_right(facing: Side) -> None:
    cells = with_door(facing, "left")
    door(cells, at(facing.counter_clockwise), facing)

    assert hinge_of(cells) == ("right", "right")


@pytest.mark.parametrize("facing", list(Side))
def test_a_door_on_the_right_hinges_it_left(facing: Side) -> None:
    cells = with_door(facing, "right")
    door(cells, at(facing.clockwise), facing)

    assert hinge_of(cells) == ("left", "left")


def test_doors_on_both_sides_fall_to_the_solids_and_then_the_written_hinge() -> None:
    cells = with_door(Side.NORTH, "right")
    door(cells, at(Side.WEST), Side.NORTH)
    door(cells, at(Side.EAST), Side.NORTH)

    assert hinge_of(cells) == ("right", "right")


def test_only_a_lower_half_beside_counts_as_a_door() -> None:
    cells = with_door(Side.NORTH, "left")
    cells[(HERE.x - 1, -1, HERE.z)] = "oak_door[facing=north,half=lower]"
    cells[at(Side.WEST)] = "oak_door[facing=north,half=upper]"

    assert hinge_of(cells) == ("left", "left")


def test_the_upper_half_is_rewritten_from_the_lower() -> None:
    cells = {
        ORIGIN: "oak_door[facing=east,half=lower,hinge=right,open=true,powered=true]",
        (HERE.x, 1, HERE.z): "oak_door[facing=west,half=upper,hinge=left,open=false]",
    }

    upper = finalize(built(cells)).get_block(HERE.x, 1, HERE.z)

    assert upper.as_dict() == {
        "facing": "east",
        "half": "upper",
        "hinge": "right",
        "open": "true",
        "powered": "true",
    }


def test_a_lower_half_alone_names_the_upper_half_to_place() -> None:
    with pytest.raises(DoorHalfMissing) as raised:
        finalize(built({ORIGIN: "oak_door[facing=east]"}))

    message = str(raised.value)
    assert "(5, 1, 5)" in message
    assert "minecraft:oak_door[facing=east,half=upper" in message
    assert "\n" not in message


def test_an_upper_half_alone_names_the_lower_half_to_place() -> None:
    with pytest.raises(DoorHalfMissing) as raised:
        finalize(built({(5, 1, 5): "oak_door[half=upper]"}))

    assert "(5, 0, 5)" in str(raised.value)
    assert "half=lower" in str(raised.value)


def test_an_upper_half_over_a_different_door_is_missing_its_lower_half() -> None:
    with pytest.raises(DoorHalfMissing):
        finalize(built({ORIGIN: "spruce_door", (5, 1, 5): "oak_door[half=upper]"}))


def test_an_empty_grid_finalizes_to_an_empty_grid() -> None:
    assert len(finalize(Grid())) == 0
