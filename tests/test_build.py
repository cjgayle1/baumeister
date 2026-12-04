import pytest

from baumeister.block import BlockState
from baumeister.build import Build
from baumeister.grid import Grid

STONE = BlockState("stone")


def test_a_build_carries_the_grid_and_the_events_it_has_so_far() -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 1, 0, 1, STONE, label="floor")

    build = Build.of(grid)

    assert build.grid is grid
    assert build.events == grid.events
    assert len(build.events) == 4


def test_the_events_are_a_snapshot_a_later_write_cannot_change() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    build = Build.of(grid)

    grid.set_block(0, 1, 0, STONE)

    assert len(build.events) == 1
    assert len(grid.events) == 2


def test_the_grid_is_the_truth_for_state_and_a_later_write_shows_through() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    build = Build.of(grid)

    grid.set_finalized(0, 0, 0, BlockState("oak_planks"))

    assert list(build.grid.blocks()) == list(grid.blocks())
    assert build.grid.get_block(0, 0, 0) == BlockState("oak_planks")
    assert build.events[0].state == STONE


def test_a_build_of_an_empty_grid_is_empty() -> None:
    build = Build.of(Grid())

    assert build.events == ()
    assert list(build.grid.blocks()) == []
    assert build.grid.bounds() is None


def test_a_build_is_frozen() -> None:
    build = Build.of(Grid())

    with pytest.raises(Exception):  # noqa: B017
        build.events = ()  # type: ignore[misc]
