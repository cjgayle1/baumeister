"""What the two post-hoc verbs promise: the material moves, the geometry does not.

Every case here runs over a shell written first with the raw verbs, because that is the order an
author works in: build the massing, then dress it. The occupancy of the grid before and after is
what the geometry assertions compare, so a verb that added or cleared one cell fails whatever it
did to the palette.

The draw count is asserted rather than described, with a `random.Random` subclass that counts its
own calls, because DP27's promise is a number.
"""

import random
from typing import NamedTuple

import pytest

from baumeister.api.materials import MaterialSet
from baumeister.api.postprocess import BadChance, NotAMaterialChange, replace, scatter
from baumeister.api.region import Region
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry

BOX = Region.corners((0, 0, 0), (4, 3, 4))
INSIDE = Region.corners((1, 1, 1), (3, 2, 3))


class Counting(random.Random):
    """A generator that remembers how many values were drawn through it."""

    draws: int = 0

    def random(self) -> float:
        self.draws += 1
        return super().random()


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


def shell(rng: random.Random | None = None) -> Built:
    grid = Grid()
    b = BuildContext(grid, rng or random.Random(0), default_registry())
    for cell in BOX.cells():
        if cell in INSIDE:
            continue
        b.set_block(cell.x, cell.y, cell.z, "cobblestone")
    return Built(grid, b)


def occupancy(built: Built) -> set[Cell]:
    return set(dict(built.grid.blocks()))


def names(built: Built) -> set[str]:
    return {state.name for _, state in built.grid.blocks()}


def labels(built: Built) -> set[str | None]:
    return {event.label for event in built.grid.events}


def test_a_replaced_box_keeps_every_cell_it_had_and_gains_none() -> None:
    built = shell()
    before = occupancy(built)

    replace(built.b, BOX, "cobblestone", "stone_bricks")

    assert occupancy(built) == before
    assert names(built) == {BlockState("stone_bricks").name}


def test_replace_touches_no_cell_outside_its_region() -> None:
    built = shell()

    replace(built.b, Region.corners((0, 0, 0), (0, 3, 4)), "cobblestone", "stone_bricks")

    placed = dict(built.grid.blocks())
    assert placed[Cell(0, 0, 0)] == BlockState("stone_bricks")
    assert placed[Cell(4, 0, 0)] == BlockState("cobblestone")


def test_a_roof_of_stairs_keeps_every_facing_and_every_half() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    written = {
        Cell(0, 0, 0): "oak_stairs[facing=north,half=bottom]",
        Cell(1, 0, 0): "oak_stairs[facing=south,half=bottom]",
        Cell(2, 0, 0): "oak_stairs[facing=east,half=top]",
        Cell(3, 0, 0): "oak_stairs[facing=west,half=top]",
    }
    for cell, state in written.items():
        b.set_block(cell.x, cell.y, cell.z, state)

    replace(b, Region.corners((0, 0, 0), (3, 0, 0)), "oak_stairs", "stone_brick_stairs")

    placed = dict(grid.blocks())
    for cell, state in written.items():
        was = BlockState.parse(state)
        assert placed[cell].name == BlockState("stone_brick_stairs").name
        assert placed[cell].get("facing") == was.get("facing")
        assert placed[cell].get("half") == was.get("half")


def test_a_pattern_with_properties_matches_only_the_cells_that_carry_them() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(0, 0, 0, "oak_stairs[half=bottom]")
    b.set_block(1, 0, 0, "oak_stairs[half=top]")

    replace(b, Region.corners((0, 0, 0), (1, 0, 0)), "oak_stairs[half=bottom]", "spruce_stairs")

    placed = dict(grid.blocks())
    assert placed[Cell(0, 0, 0)].name == BlockState("spruce_stairs").name
    assert placed[Cell(1, 0, 0)].name == BlockState("oak_stairs").name


def test_a_pattern_matches_the_state_the_registry_would_complete() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(0, 0, 0, "oak_stairs")

    replace(b, Region.corners((0, 0, 0), (0, 0, 0)), "oak_stairs[half=bottom]", "spruce_stairs")

    assert dict(grid.blocks())[Cell(0, 0, 0)].name == BlockState("spruce_stairs").name


def test_a_property_the_target_cannot_carry_is_dropped_rather_than_raised_on() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(0, 0, 0, "oak_log[axis=y]")

    replace(b, Region.corners((0, 0, 0), (0, 0, 0)), "oak_log", "cobblestone")

    assert dict(grid.blocks())[Cell(0, 0, 0)] == BlockState("cobblestone")


def test_several_patterns_may_be_given_at_once() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(0, 0, 0, "cobblestone")
    b.set_block(1, 0, 0, "mossy_cobblestone")
    b.set_block(2, 0, 0, "oak_planks")

    replace(
        b,
        Region.corners((0, 0, 0), (2, 0, 0)),
        ["cobblestone", "mossy_cobblestone"],
        "stone_bricks",
    )

    placed = dict(grid.blocks())
    assert placed[Cell(0, 0, 0)].name == placed[Cell(1, 0, 0)].name
    assert placed[Cell(2, 0, 0)] == BlockState("oak_planks")


CROSSINGS = (
    ("glass", "glass_pane"),
    ("cobblestone", "torch"),
    ("white_carpet", "cobblestone"),
)
"""The first crosses shape families; the other two cross the full_block line inside one (DP24)."""


@pytest.mark.parametrize(("was", "into"), CROSSINGS)
def test_a_substitution_that_would_change_the_shape_is_refused(was: str, into: str) -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(2, 1, 3, was)

    with pytest.raises(NotAMaterialChange) as caught:
        replace(b, Region.corners((2, 1, 3), (2, 1, 3)), was, into)

    assert "(2, 1, 3)" in str(caught.value)
    assert was in str(caught.value)
    assert into in str(caught.value)
    assert dict(grid.blocks())[Cell(2, 1, 3)] == BlockState(was)


def test_replacing_a_block_with_air_is_refused_rather_than_clearing_the_cell() -> None:
    built = shell()
    before = occupancy(built)

    with pytest.raises(NotAMaterialChange):
        replace(built.b, BOX, "cobblestone", "air")

    assert occupancy(built) == before


def test_air_cells_inside_the_region_are_never_matched_and_never_written() -> None:
    built = shell()
    before = occupancy(built)

    replace(built.b, BOX, "air", "cobblestone")
    scatter(built.b, BOX, "mossy_cobblestone", chance=1.0)

    assert occupancy(built) == before
    assert len(built.grid) == len(before)


def test_scatter_at_certainty_writes_every_candidate_and_moves_no_cell() -> None:
    built = shell()
    before = occupancy(built)

    scatter(built.b, BOX, "mossy_cobblestone", chance=1.0)

    assert occupancy(built) == before
    assert names(built) == {BlockState("mossy_cobblestone").name}


def test_scatter_at_a_chance_just_above_zero_writes_nothing() -> None:
    built = shell()

    scatter(built.b, BOX, "mossy_cobblestone", chance=1e-9)

    assert names(built) == {BlockState("cobblestone").name}


def test_the_same_seed_freckles_the_same_cells_twice() -> None:
    mossy: list[set[Cell]] = []
    for _ in range(2):
        built = shell(random.Random(7))
        scatter(built.b, BOX, "mossy_cobblestone", chance=0.3)
        mossy.append(
            {
                cell
                for cell, state in built.grid.blocks()
                if state.name == BlockState("mossy_cobblestone").name
            }
        )

    assert mossy[0] == mossy[1]
    assert mossy[0]


def test_scatter_draws_one_value_per_candidate_and_one_more_per_written_cell() -> None:
    rng = Counting(11)
    built = shell(rng)
    candidates = len(built.grid)
    rng.draws = 0

    scatter(built.b, BOX, "mossy_cobblestone", chance=0.5)

    written = sum(
        1 for _, state in built.grid.blocks() if state.name == BlockState("mossy_cobblestone").name
    )
    assert 0 < written < candidates
    assert rng.draws == candidates + written


def test_scatter_with_a_find_touches_only_the_matching_cells() -> None:
    built = shell()
    built.b.set_block(0, 0, 0, "oak_planks")

    scatter(built.b, BOX, "mossy_cobblestone", chance=1.0, find="cobblestone")

    placed = dict(built.grid.blocks())
    assert placed[Cell(0, 0, 0)] == BlockState("oak_planks")
    assert placed[Cell(1, 0, 0)] == BlockState("mossy_cobblestone")


def test_scatter_refuses_a_substitution_that_would_change_the_shape() -> None:
    built = shell()

    with pytest.raises(NotAMaterialChange):
        scatter(built.b, BOX, "torch", chance=1.0)


@pytest.mark.parametrize("chance", [0.0, -0.5, 1.5])
def test_a_chance_outside_the_range_is_refused_naming_the_value(chance: float) -> None:
    built = shell()

    with pytest.raises(BadChance) as caught:
        scatter(built.b, BOX, "mossy_cobblestone", chance=chance)

    assert str(chance) in str(caught.value)


def test_a_weighted_set_draws_through_the_builds_own_generator() -> None:
    built = shell(random.Random(3))

    scatter(
        built.b,
        BOX,
        MaterialSet.of([("mossy_cobblestone", 1.0), ("stone_bricks", 1.0)]),
        chance=1.0,
    )

    assert names(built) == {
        BlockState("mossy_cobblestone").name,
        BlockState("stone_bricks").name,
    }


def test_every_write_carries_the_verbs_own_name_as_its_label() -> None:
    built = shell()
    replace(built.b, BOX, "cobblestone", "stone_bricks")
    scatter(built.b, BOX, "mossy_stone_bricks", chance=1.0)

    assert labels(built) == {None, "replace", "scatter"}


def test_two_full_cubes_swap_whatever_family_they_are_filed_under() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(0, 0, 0, "hay_block")

    replace(b, Region.corners((0, 0, 0), (0, 0, 0)), "hay_block", "cobblestone")

    assert dict(grid.blocks())[Cell(0, 0, 0)] == BlockState("cobblestone")


def test_two_blocks_that_fill_nothing_still_have_to_share_a_family() -> None:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.set_block(0, 0, 0, "oak_stairs")

    with pytest.raises(NotAMaterialChange) as caught:
        replace(b, Region.corners((0, 0, 0), (0, 0, 0)), "oak_stairs", "oak_slab")

    assert "oak_slab" in str(caught.value)
