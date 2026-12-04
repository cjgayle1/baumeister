"""The pass contract: a new grid, the same history, only owned properties recomputed."""

import pytest

from baumeister.block import BlockState
from baumeister.finalize import DoorHalfMissing, finalize
from baumeister.grid import Grid
from baumeister.registry import ShapeFamily, default_registry, owned_properties
from fixtures.structures import FIXTURES, built, fence_pair

FAMILY_FIXTURES = ("fences", "walls", "panes", "stairs", "doors")
LONE_DOOR_HALVES = ("one of every shape family", "a palette past one varint byte")
FINALIZABLE = sorted(set(FIXTURES) - set(LONE_DOOR_HALVES))
COPIED_TO_AN_UPPER_DOOR_HALF = frozenset({"facing", "hinge", "open", "powered"})


def snapshot(grid: Grid) -> tuple[dict[object, object], tuple[object, ...]]:
    return dict(grid.blocks()), grid.events


@pytest.mark.parametrize("name", FINALIZABLE)
def test_the_input_grid_is_never_changed(name: str) -> None:
    grid = FIXTURES[name]()
    before = snapshot(grid)

    finalize(grid)

    assert snapshot(grid) == before


@pytest.mark.parametrize("name", FINALIZABLE)
def test_the_events_are_the_input_events(name: str) -> None:
    grid = FIXTURES[name]()

    assert finalize(grid).events == grid.events


@pytest.mark.parametrize("name", FINALIZABLE)
def test_no_cell_appears_or_disappears(name: str) -> None:
    grid = FIXTURES[name]()

    assert {cell for cell, _ in finalize(grid).blocks()} == {cell for cell, _ in grid.blocks()}


@pytest.mark.parametrize("name", FAMILY_FIXTURES)
def test_only_owned_properties_change(name: str) -> None:
    registry = default_registry()
    grid = FIXTURES[name]()
    before = dict(grid.blocks())

    for cell, state in finalize(grid).blocks():
        written = registry.complete(before[cell]).as_dict()
        owned = owned_properties(registry.family(state.name))
        if state.get("half") == "upper" and registry.family(state.name) is ShapeFamily.DOOR:
            owned = owned | COPIED_TO_AN_UPPER_DOOR_HALF
        changed = {key for key, value in state.as_dict().items() if written[key] != value}
        assert changed <= owned, (cell, changed)


@pytest.mark.parametrize("name", FINALIZABLE)
def test_finalizing_twice_changes_nothing(name: str) -> None:
    once = finalize(FIXTURES[name]())

    assert dict(finalize(once).blocks()) == dict(once.blocks())


@pytest.mark.parametrize("name", FINALIZABLE)
def test_every_written_state_is_one_the_registry_allows_and_complete(name: str) -> None:
    registry = default_registry()

    for _, state in finalize(FIXTURES[name]()).blocks():
        registry.validate(state)
        assert state == registry.complete(state)


def test_a_block_outside_every_family_is_kept_as_written() -> None:
    grid = built({(0, 0, 0): "oak_stairs[facing=east]", (5, 0, 0): "stone"})

    assert finalize(grid).get_block(5, 0, 0) == grid.get_block(5, 0, 0)


def test_a_state_left_incomplete_comes_back_completed() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, BlockState("oak_fence"))

    assert finalize(grid).get_block(0, 0, 0) == default_registry().state("oak_fence")


def test_an_overwritten_and_cleared_history_is_kept() -> None:
    grid = fence_pair()
    grid.set_block(1, 0, 0, default_registry().state("stone"), label="swap")
    grid.set_block(3, 0, 0, default_registry().state("stone"))
    grid.set_block(3, 0, 0, default_registry().state("air"))

    result = finalize(grid)

    assert result.events == grid.events
    assert result.get_block(0, 0, 0).get("east") == "true"
    assert (3, 0, 0) not in result


@pytest.mark.parametrize("name", LONE_DOOR_HALVES)
def test_a_fixture_with_a_lone_door_half_is_refused(name: str) -> None:
    with pytest.raises(DoorHalfMissing):
        finalize(FIXTURES[name]())
