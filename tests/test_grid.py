import pytest

from baumeister.block import BlockState
from baumeister.grid import AIR, Bounds, Cell, Grid, MissingCell

STONE = BlockState("stone")
PLANKS = BlockState("oak_planks")
STAIRS = BlockState.parse("oak_stairs[facing=east,half=top]")
CAVE_AIR = BlockState("cave_air")


def test_a_written_cell_reads_back() -> None:
    grid = Grid()

    grid.set_block(1, 2, 3, STONE)
    grid.set_block(4, 5, 6, STAIRS)

    assert grid.get_block(1, 2, 3) == STONE
    assert grid.get_block(4, 5, 6) == STAIRS
    assert len(grid) == 2


def test_an_untouched_cell_is_air_and_is_not_in_the_grid() -> None:
    grid = Grid()

    assert grid.get_block(0, 0, 0) == AIR
    assert (0, 0, 0) not in grid

    grid.set_block(0, 0, 0, STONE)

    assert (0, 0, 0) in grid


def test_writing_air_clears_the_cell_and_still_records_an_event() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)

    grid.set_block(0, 0, 0, AIR)

    assert len(grid) == 0
    assert (0, 0, 0) not in grid
    assert grid.get_block(0, 0, 0) == AIR
    assert len(grid.events) == 2
    assert grid.events[1].state == AIR


def test_cave_air_is_a_block_like_any_other() -> None:
    grid = Grid()

    grid.set_block(0, 0, 0, CAVE_AIR)

    assert len(grid) == 1
    assert grid.get_block(0, 0, 0) == CAVE_AIR
    assert (0, 0, 0) in grid


def test_an_overwrite_keeps_one_cell_and_both_events_in_write_order() -> None:
    grid = Grid()

    grid.set_block(0, 0, 0, STONE)
    grid.set_block(0, 0, 0, PLANKS)

    assert len(grid) == 1
    assert grid.get_block(0, 0, 0) == PLANKS
    assert [placed.state for placed in grid.events] == [STONE, PLANKS]


def test_a_label_reaches_the_event() -> None:
    grid = Grid()

    grid.set_block(0, 0, 0, STONE, label="floor")
    grid.set_block(0, 1, 0, STONE)

    assert [placed.label for placed in grid.events] == ["floor", None]


def test_bounds_are_none_while_nothing_is_placed() -> None:
    grid = Grid()

    assert grid.bounds() is None

    grid.set_block(0, 0, 0, STONE)
    grid.set_block(0, 0, 0, AIR)

    assert grid.bounds() is None


def test_one_cell_bounds_to_itself() -> None:
    grid = Grid()

    grid.set_block(3, 4, 5, STONE)

    bounds = grid.bounds()
    assert bounds == Bounds(min=Cell(3, 4, 5), max=Cell(3, 4, 5))
    assert bounds is not None
    assert bounds.size == (1, 1, 1)
    assert bounds.volume == 1


def test_bounds_span_negative_coordinates() -> None:
    grid = Grid()

    grid.set_block(-4, -1, 2, STONE)
    grid.set_block(1, 3, -6, STONE)

    bounds = grid.bounds()
    assert bounds is not None
    assert bounds.min == (-4, -1, -6)
    assert bounds.max == (1, 3, 2)
    assert bounds.size == (6, 5, 9)
    assert bounds.volume == 270


def test_blocks_come_out_in_y_then_z_then_x_whatever_order_they_went_in() -> None:
    grid = Grid()
    shuffled = [(1, 1, 1), (0, 0, 1), (1, 0, 0), (0, 1, 0), (0, 0, 0), (1, 1, 0)]
    for x, y, z in shuffled:
        grid.set_block(x, y, z, STONE)

    assert [cell for cell, _ in grid.blocks()] == [
        Cell(0, 0, 0),
        Cell(1, 0, 0),
        Cell(0, 0, 1),
        Cell(0, 1, 0),
        Cell(1, 1, 0),
        Cell(1, 1, 1),
    ]


def test_blocks_hands_out_the_state_of_each_cell() -> None:
    grid = Grid()

    grid.set_block(0, 1, 0, PLANKS)
    grid.set_block(0, 0, 0, STONE)

    assert list(grid.blocks()) == [(Cell(0, 0, 0), STONE), (Cell(0, 1, 0), PLANKS)]


def test_fill_takes_its_corners_in_any_order() -> None:
    low, high = Grid(), Grid()

    low.fill(0, 0, 0, 2, 1, 1, STONE)
    high.fill(2, 1, 1, 0, 0, 0, STONE)

    assert list(low.blocks()) == list(high.blocks())
    assert len(low) == 12
    assert low.bounds() == Bounds(min=Cell(0, 0, 0), max=Cell(2, 1, 1))


def test_fill_writes_its_events_in_y_then_z_then_x() -> None:
    grid = Grid()

    grid.fill(0, 0, 0, 1, 1, 1, STONE, label="floor")

    assert [(placed.x, placed.y, placed.z) for placed in grid.events] == [
        (0, 0, 0),
        (1, 0, 0),
        (0, 0, 1),
        (1, 0, 1),
        (0, 1, 0),
        (1, 1, 0),
        (0, 1, 1),
        (1, 1, 1),
    ]
    assert {placed.label for placed in grid.events} == {"floor"}


def test_a_one_cell_fill_is_a_set_block() -> None:
    filled, placed = Grid(), Grid()

    filled.fill(2, 2, 2, 2, 2, 2, STONE, label="post")
    placed.set_block(2, 2, 2, STONE, label="post")

    assert list(filled.blocks()) == list(placed.blocks())
    assert filled.events == placed.events


def test_fill_with_air_clears_the_box() -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 1, 1, 1, STONE)

    grid.fill(0, 0, 0, 1, 1, 1, AIR)

    assert len(grid) == 0
    assert len(grid.events) == 16


def test_set_finalized_changes_the_state_and_records_nothing() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, BlockState("oak_fence"))

    grid.set_finalized(0, 0, 0, BlockState.parse("oak_fence[north=true]"))

    assert str(grid.get_block(0, 0, 0)) == "minecraft:oak_fence[north=true]"
    assert len(grid.events) == 1
    assert str(grid.events[0].state) == "minecraft:oak_fence"
    assert len(grid) == 1


def test_set_finalized_refuses_a_cell_that_is_not_placed() -> None:
    grid = Grid()

    with pytest.raises(MissingCell) as raised:
        grid.set_finalized(3, -4, 5, STONE)

    assert "3" in str(raised.value)
    assert "-4" in str(raised.value)
    assert "5" in str(raised.value)


def test_the_event_log_the_grid_hands_out_cannot_be_edited() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)

    events = grid.events
    grid.set_block(0, 1, 0, STONE)

    assert isinstance(events, tuple)
    assert len(events) == 1
    assert len(grid.events) == 2


def test_bounds_and_cells_are_frozen() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    bounds = grid.bounds()
    assert bounds is not None

    with pytest.raises(Exception):  # noqa: B017
        bounds.min = Cell(1, 1, 1)  # type: ignore[misc]
    with pytest.raises(Exception):  # noqa: B017
        bounds.min.x = 1  # type: ignore[misc]
