"""What a build is made of, counted by material, and which way each material points.

The oak stairs are the case that says `materials` is a material histogram and not a state
histogram: the hut places them facing four ways, and all 32 of them are one line in the answer.
They are also the case `orientations` exists for, because that one line is the whole reason a
stair facing the wrong way changes no number a build-level count can show.
"""

from collections.abc import Callable

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import TOP_MATERIALS, materials, orientations, top_materials

GridFactory = Callable[[str], Grid]

HUT_CELLS = 222
HUT_MATERIALS = 7
HUT_STAIRS = 32
HUT_STAIR_FACINGS = 4
STONE = BlockState("stone")


def stairs(facings: list[str]) -> Grid:
    """One east-west course of oak stairs, one a cell, facing as asked."""
    grid = Grid()
    for x, facing in enumerate(facings):
        grid.set_block(x, 0, 0, BlockState("oak_stairs", (("facing", facing), ("half", "bottom"))))
    return grid


def test_the_counts_add_back_up_to_the_build(fixture_grid: GridFactory) -> None:
    counts = materials(fixture_grid("hut"))

    assert sum(counts.values()) == HUT_CELLS
    assert len(counts) == HUT_MATERIALS


def test_the_order_is_descending_by_count_then_ascending_by_name() -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 2, 0, 0, STONE)
    grid.set_block(0, 1, 0, BlockState("oak_planks"))
    grid.set_block(1, 1, 0, BlockState("birch_planks"))

    assert list(materials(grid).items()) == [
        ("minecraft:stone", 3),
        ("minecraft:birch_planks", 1),
        ("minecraft:oak_planks", 1),
    ]


def test_one_material_facing_four_ways_is_counted_once(fixture_grid: GridFactory) -> None:
    counts = materials(fixture_grid("hut"))

    facings = {
        state.get("facing") for _, state in fixture_grid("hut").blocks() if "stairs" in state.name
    }

    assert counts["minecraft:oak_stairs"] == HUT_STAIRS
    assert len(facings) > 1


def test_the_top_of_a_short_list_is_the_whole_list(fixture_grid: GridFactory) -> None:
    counts = materials(fixture_grid("hut"))

    assert top_materials(counts) == tuple(counts.items())
    assert len(counts) < TOP_MATERIALS


def test_the_top_is_capped_and_sorted_whatever_order_it_is_handed() -> None:
    counts = {f"minecraft:block_{index:02d}": index for index in range(20)}

    top = top_materials(counts)

    assert len(top) == TOP_MATERIALS
    assert top[0] == ("minecraft:block_19", 19)
    assert top[-1] == ("minecraft:block_10", 10)


def test_a_material_that_points_one_way_is_left_out_of_the_tally() -> None:
    """DP4: a family that points one way tells the reader nothing and would double the table."""
    grid = stairs(["south"] * 4)
    grid.set_block(0, 1, 0, STONE)

    assert orientations(grid) == {}
    assert len(materials(grid)) == 2


def test_the_majority_comes_first_and_the_odd_one_out_is_last() -> None:
    tally = orientations(stairs(["south", "south", "north", "south", "south"]))

    assert list(tally["minecraft:oak_stairs"].items()) == [
        ("minecraft:oak_stairs[facing=south,half=bottom]", 4),
        ("minecraft:oak_stairs[facing=north,half=bottom]", 1),
    ]


def test_states_of_one_count_break_ties_by_ascending_state() -> None:
    tally = orientations(stairs(["west", "north", "east"]))

    assert list(tally["minecraft:oak_stairs"]) == [
        "minecraft:oak_stairs[facing=east,half=bottom]",
        "minecraft:oak_stairs[facing=north,half=bottom]",
        "minecraft:oak_stairs[facing=west,half=bottom]",
    ]


def test_the_names_read_in_the_same_order_as_the_histogram_above_them() -> None:
    grid = stairs(["north", "south", "east"])
    for z, facing in enumerate(("north", "south")):
        grid.set_block(0, 1, z, BlockState("oak_trapdoor", (("facing", facing), ("half", "top"))))
    for z, axis in enumerate(("x", "y", "z", "x")):
        grid.set_block(1, 1, z, BlockState("oak_log", (("axis", axis),)))

    tally = orientations(grid)

    assert list(tally) == ["minecraft:oak_log", "minecraft:oak_stairs", "minecraft:oak_trapdoor"]
    assert list(tally) == [name for name in materials(grid) if name in tally]


def test_the_tally_adds_back_up_to_the_histogram_for_the_names_it_holds(
    fixture_grid: GridFactory,
) -> None:
    grid = fixture_grid("hut")

    counts = materials(grid)
    tally = orientations(grid)

    assert set(tally) == {"minecraft:oak_stairs"}
    assert len(tally["minecraft:oak_stairs"]) == HUT_STAIR_FACINGS
    for name, states in tally.items():
        assert sum(states.values()) == counts[name]


def test_a_door_is_not_split_by_the_half_it_is_made_of(fixture_grid: GridFactory) -> None:
    """The hut's door is two cells, upper and lower, both facing one way: one shown state."""
    grid = fixture_grid("hut")

    assert materials(grid)["minecraft:oak_door"] == 2
    assert "minecraft:oak_door" not in orientations(grid)
