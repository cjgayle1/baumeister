"""What holds a block up, and what the interior primitives guarantee about the cells they write.

No property-testing library is installed and none is being added, so a property here is a loop
over a hand-built spread, the way `tests/test_api_region.py` states a region's. The spread is the
storey: a lower floor course, an upper floor course and a wall to hang things on.

The support cases are the whole of the module's one design call. Every block the shipped table
names is asserted to read the support it should, a block with no row reads `NONE`, and the
placements are asserted against a grid rather than against the table, so a rule that is right on
paper and wrong against the game's own shape facts still fails.
"""

import random
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

import pytest

from baumeister.api import catalog, entry
from baumeister.api.interior import (
    BadRun,
    NoSupport,
    NotALight,
    NotAPartition,
    Support,
    interior_wall,
    ladder,
    light,
    place,
    stair_run,
    support_of,
    supported,
)
from baumeister.api.materials import MaterialSet
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.block import BlockState
from baumeister.blueprint import Blueprint, BuildContext, run_blueprint
from baumeister.finalize import finalize
from baumeister.finalize.facts import default_facts
from baumeister.grid import AIR, Cell, Grid
from baumeister.palette import Tier, default_tiers
from baumeister.registry import default_registry
from fixtures.gate_p2_house import GROUND, STAIR, UPPER

FLOOR_Y = 0
WALL_X = 0
STANDING = (4, 1, 4)
"""A cell on the floor course, clear of the wall, where a floor-supported block goes."""


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


@pytest.fixture
def built() -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.fill(0, FLOOR_Y, 0, 9, FLOOR_Y, 9, "cobblestone")
    b.fill(WALL_X, 1, 0, WALL_X, 5, 9, "cobblestone")
    b.fill(0, 6, 0, 9, 6, 9, "cobblestone")
    return Built(grid, b)


def placed(built: Built) -> dict[Cell, BlockState]:
    return dict(built.grid.blocks())


def labels_at(built: Built, cell: tuple[int, int, int]) -> list[str | None]:
    return [
        event.label for event in built.grid.events if (event.x, event.y, event.z) == tuple(cell)
    ]


def lamps() -> Iterator[str]:
    groups = default_tiers().groups
    for tier in (Tier.CORE, Tier.DECOR):
        yield from groups[tier].get("light", ())


SUPPORTS = (
    ("torch", {Support.FLOOR}),
    ("soul_torch", {Support.FLOOR}),
    ("copper_torch", {Support.FLOOR}),
    ("campfire", {Support.FLOOR}),
    ("soul_campfire", {Support.FLOOR}),
    ("flower_pot", {Support.FLOOR}),
    ("decorated_pot", {Support.FLOOR}),
    ("lectern", {Support.FLOOR}),
    ("candle", {Support.FLOOR}),
    ("white_candle", {Support.FLOOR}),
    ("white_carpet", {Support.GROUND}),
    ("white_bed", {Support.FLOOR}),
    ("oak_sign", {Support.FLOOR}),
    ("potted_oak_sapling", {Support.FLOOR}),
    ("lantern", {Support.FLOOR}),
    ("lantern[hanging=true]", {Support.CEILING}),
    ("soul_lantern[hanging=true]", {Support.CEILING}),
    ("oak_hanging_sign", {Support.CEILING}),
    ("oak_wall_hanging_sign", {Support.WALL}),
    ("wall_torch", {Support.WALL}),
    ("soul_wall_torch", {Support.WALL}),
    ("oak_wall_sign", {Support.WALL}),
    ("white_wall_banner", {Support.WALL}),
    ("ladder", {Support.WALL}),
    ("iron_chain", {Support.FLOOR, Support.CEILING}),
    ("copper_chain", {Support.FLOOR, Support.CEILING}),
    ("cobblestone", {Support.NONE}),
    ("barrel", {Support.NONE}),
    ("sea_lantern", {Support.NONE}),
    ("jack_o_lantern", {Support.NONE}),
    ("cobblestone_wall", {Support.NONE}),
    ("oak_stairs", {Support.NONE}),
)
"""Every row the hand-set table carries, and the blocks that must fall through it to NONE."""


@pytest.mark.parametrize(("block", "wanted"), SUPPORTS, ids=lambda value: str(value))
def test_the_support_table_answers_what_it_says_it_answers(
    block: str, wanted: set[Support]
) -> None:
    assert support_of(block) == frozenset(wanted)


def test_a_block_the_table_never_heard_of_needs_nothing() -> None:
    assert support_of("hay_block") == frozenset({Support.NONE})
    assert support_of(BlockState.parse("oak_leaves")) == frozenset({Support.NONE})


def test_the_lantern_flips_on_its_own_hanging_property() -> None:
    assert support_of("lantern[hanging=false]") == frozenset({Support.FLOOR})
    assert support_of("lantern[hanging=true]") == frozenset({Support.CEILING})


def test_a_wall_hanging_sign_hangs_on_the_wall_and_a_standing_one_on_the_ceiling() -> None:
    assert support_of("oak_wall_hanging_sign") == frozenset({Support.WALL})
    assert support_of("spruce_hanging_sign") == frozenset({Support.CEILING})


def test_a_torch_on_a_full_block_is_placed(built: Built) -> None:
    region = place(built.b, STANDING, "torch")

    assert placed(built)[Cell(*STANDING)] == BlockState("torch")
    assert region.min == Cell(*STANDING) and region.max == Cell(*STANDING)


def test_a_torch_with_nothing_under_it_is_refused_naming_the_cell(built: Built) -> None:
    with pytest.raises(NoSupport) as caught:
        place(built.b, (4, 3, 4), "torch")

    assert "(4, 3, 4)" in str(caught.value)
    assert "torch" in str(caught.value)
    assert "(4, 2, 4)" in str(caught.value)
    assert Cell(4, 3, 4) not in placed(built)


@pytest.mark.parametrize("under", ["white_carpet", "oak_slab[type=bottom]", "torch", "dirt_path"])
def test_a_torch_on_something_that_offers_no_top_face_is_refused(built: Built, under: str) -> None:
    built.b.set_block(4, 1, 4, under)

    with pytest.raises(NoSupport) as caught:
        place(built.b, (4, 2, 4), "torch")

    assert "(4, 2, 4)" in str(caught.value)


@pytest.mark.parametrize("under", ["oak_slab[type=top]", "oak_slab[type=double]", "cobblestone"])
def test_a_top_slab_a_double_slab_and_a_full_block_all_hold_a_torch(
    built: Built, under: str
) -> None:
    built.b.set_block(4, 1, 4, under)

    place(built.b, (4, 2, 4), "torch")

    assert Cell(4, 2, 4) in placed(built)


def test_top_stairs_hold_a_torch_and_bottom_stairs_do_not(built: Built) -> None:
    built.b.set_block(4, 1, 4, "oak_stairs[half=top]")
    built.b.set_block(5, 1, 4, "oak_stairs[half=bottom]")

    place(built.b, (4, 2, 4), "torch")

    with pytest.raises(NoSupport):
        place(built.b, (5, 2, 4), "torch")


@pytest.mark.parametrize("post", ["spruce_fence", "cobblestone_wall", "oak_fence_gate"])
def test_a_lamp_stands_on_a_post(built: Built, post: str) -> None:
    """The garden lamp on its post. The paste lane says the game keeps all three
    (`tests/test_paste_support.py`), and this says so without a container."""
    built.b.set_block(4, 1, 4, post)

    light(built.b, (4, 2, 4), "lantern")

    assert placed(built)[Cell(4, 2, 4)] == BlockState("lantern")


@pytest.mark.parametrize("post", ["spruce_fence", "cobblestone_wall"])
def test_a_lamp_hangs_under_a_post(built: Built, post: str) -> None:
    """The garden lamp on its bracket. The paste lane says the game keeps both."""
    built.b.set_block(4, 3, 4, post)

    light(built.b, (4, 2, 4), "lantern[hanging=true]")

    assert placed(built)[Cell(4, 2, 4)] == BlockState.parse("lantern[hanging=true]")


def test_a_lantern_does_not_hang_under_a_fence_gate(built: Built) -> None:
    """The gate's centre rule answers the top face and nothing else: the paste lane keeps a
    lantern stood on a gate and strips one hung under it, so `place` refuses the hung one."""
    built.b.set_block(4, 3, 4, "oak_fence_gate")

    with pytest.raises(NoSupport) as caught:
        light(built.b, (4, 2, 4), "lantern[hanging=true]")

    assert "(4, 2, 4)" in str(caught.value)
    assert "(4, 3, 4)" in str(caught.value)
    assert Cell(4, 2, 4) not in placed(built)


def test_a_lantern_with_air_under_it_is_still_refused_naming_the_cell(built: Built) -> None:
    """The widening is a widening and not a door left open: nothing under it is still nothing."""
    with pytest.raises(NoSupport) as caught:
        light(built.b, (4, 3, 4), "lantern")

    assert "(4, 3, 4)" in str(caught.value)
    assert "(4, 2, 4)" in str(caught.value)
    assert Cell(4, 3, 4) not in placed(built)


def test_a_carpet_lies_on_a_dirt_path_and_a_lantern_does_not(built: Built) -> None:
    """Support.GROUND, probed: the game keeps a carpet on anything that is not air, and strips a
    lantern off a path that offers no top face."""
    built.b.set_block(4, 1, 4, "dirt_path")

    place(built.b, (4, 2, 4), "moss_carpet")

    assert Cell(4, 2, 4) in placed(built)
    with pytest.raises(NoSupport):
        place(built.b, (5, 2, 4), "lantern")


def test_a_carpet_on_air_is_refused(built: Built) -> None:
    with pytest.raises(NoSupport) as caught:
        place(built.b, (4, 3, 4), "moss_carpet")

    assert "(4, 2, 4)" in str(caught.value)


def test_a_hanging_lantern_needs_the_cell_above_and_gets_it_from_the_ceiling(
    built: Built,
) -> None:
    place(built.b, (4, 5, 4), "lantern[hanging=true]")

    assert placed(built)[Cell(4, 5, 4)] == BlockState.parse("lantern[hanging=true]")

    with pytest.raises(NoSupport) as caught:
        place(built.b, (4, 3, 4), "lantern[hanging=true]")

    assert "(4, 4, 4)" in str(caught.value)


def test_a_wall_torch_on_a_full_block_is_placed_facing_away_from_it(built: Built) -> None:
    place(built.b, (WALL_X + 1, 3, 4), "wall_torch", facing=Direction.EAST)

    assert placed(built)[Cell(WALL_X + 1, 3, 4)] == BlockState.parse("wall_torch[facing=east]")


def test_a_wall_torch_facing_away_from_the_wall_it_needs_is_refused(built: Built) -> None:
    with pytest.raises(NoSupport) as caught:
        place(built.b, (WALL_X + 1, 3, 4), "wall_torch", facing=Direction.WEST)

    assert "(2, 3, 4)" in str(caught.value)


def test_a_wall_mounted_block_with_no_facing_is_refused_saying_so(built: Built) -> None:
    with pytest.raises(NoSupport) as caught:
        place(built.b, (WALL_X + 1, 3, 4), "wall_torch")

    assert "facing" in str(caught.value)
    assert Cell(WALL_X + 1, 3, 4) not in placed(built)


def test_the_facing_argument_wins_over_one_already_in_the_state(built: Built) -> None:
    place(built.b, (WALL_X + 1, 3, 4), "wall_torch[facing=north]", facing=Direction.EAST)

    assert placed(built)[Cell(WALL_X + 1, 3, 4)] == BlockState.parse("wall_torch[facing=east]")


def test_a_block_that_needs_nothing_is_placed_in_mid_air(built: Built) -> None:
    place(built.b, (4, 3, 4), "barrel")

    assert Cell(4, 3, 4) in placed(built)


def test_place_writes_the_state_as_written_and_never_completes_it(built: Built) -> None:
    place(built.b, STANDING, "torch")

    assert placed(built)[Cell(*STANDING)].properties == ()


def test_light_accepts_every_lamp_the_tier_file_lists(built: Built) -> None:
    for index, name in enumerate(lamps()):
        z = index + 1
        built.b.set_block(WALL_X + 1, 1, z, "cobblestone")
        wall = Support.WALL in support_of(name)
        light(
            built.b,
            (WALL_X + 1, 2, z),
            name,
            facing=Direction.EAST if wall else None,
        )

        assert Cell(WALL_X + 1, 2, z) in placed(built), name


def test_light_refuses_a_block_that_is_not_a_lamp(built: Built) -> None:
    with pytest.raises(NotALight) as caught:
        light(built.b, STANDING, "barrel")

    assert "barrel" in str(caught.value)
    assert "lantern" in str(caught.value)


def test_light_defaults_to_a_lantern(built: Built) -> None:
    light(built.b, STANDING)

    assert placed(built)[Cell(*STANDING)] == BlockState("lantern")


def test_light_refuses_a_lamp_with_no_support_the_way_place_does(built: Built) -> None:
    with pytest.raises(NoSupport):
        light(built.b, (4, 3, 4))


def test_an_unknown_block_fails_with_the_registrys_own_message(built: Built) -> None:
    with pytest.raises(Exception) as caught:
        place(built.b, STANDING, "brick_torch")

    assert "brick_torch" in str(caught.value)


def test_each_primitive_leaves_its_own_name_on_the_cell_it_writes(built: Built) -> None:
    place(built.b, STANDING, "torch")
    light(built.b, (5, 1, 4))

    assert labels_at(built, STANDING) == ["place"]
    assert labels_at(built, (5, 1, 4)) == ["light"]


def test_every_catalog_entry_resolves_by_name_and_takes_the_context_first() -> None:
    found = catalog()

    assert found != ()
    for registered in found:
        assert entry(registered.name) is registered
        assert next(iter(registered.signature.parameters)) == "b"


def test_supported_answers_what_place_would_do_without_writing(built: Built) -> None:
    """The stronger half of the question, asked ahead: a lantern on a full block and on a fence
    post, a hanging one under a fence and under a fence gate, one over air, and a full block."""
    place(built.b, (4, 1, 6), "oak_fence")
    place(built.b, (4, 1, 8), "oak_fence_gate")
    before = len(built.grid.events)

    assert supported(built.b, STANDING, "lantern")
    assert supported(built.b, (4, 2, 6), "lantern")
    assert supported(built.b, (4, 0, 6), "lantern[hanging=true]")
    assert not supported(built.b, (4, 0, 8), "lantern[hanging=true]")
    assert not supported(built.b, (4, 3, 4), "lantern")
    assert supported(built.b, (4, 5, 4), "barrel")
    assert len(built.grid.events) == before


def test_supported_refuses_a_wall_mounted_block_with_no_facing_as_place_does(
    built: Built,
) -> None:
    with pytest.raises(NoSupport) as caught:
        supported(built.b, (1, 1, 4), "wall_torch")

    assert "facing=" in str(caught.value)
    assert supported(built.b, (1, 1, 4), "wall_torch", facing=Direction.EAST)
    assert not supported(built.b, (1, 1, 4), "wall_torch", facing=Direction.WEST)


def test_a_wall_mount_reads_the_sturdy_face_and_not_just_the_occupancy(built: Built) -> None:
    built.b.set_block(4, 3, 5, "oak_stairs[half=top,facing=north]")

    place(built.b, (4, 3, 4), "wall_torch", facing=Direction.NORTH)

    with pytest.raises(NoSupport):
        place(built.b, (5, 3, 5), "wall_torch", facing=Direction.EAST)


LOW, HIGH = 0, 13
CROSS = 5
RISES = (1, 2, 3, 4, 5, 6, 7, 8)
"""Every storey height a cottage plausibly has, which is the spread the climb is stated over."""

STAIRS = MaterialSet.of("spruce_stairs", secondary="spruce_planks")


class Flight(NamedTuple):
    built: Built
    region: Region
    start: Cell


def occupied(grid: Grid, cell: tuple[int, int, int]) -> bool:
    return grid.get_block(*cell).name != AIR.name


def mountable(grid: Grid, cell: tuple[int, int, int]) -> bool:
    """A cell a climber can step up onto: occupied, but not by a full cube."""
    state = grid.get_block(*cell)
    if state.name == AIR.name:
        return False
    return not default_facts().of(default_registry().complete(state)).full_block


def top_of_climb(grid: Grid, start: Cell, facing: Direction) -> int:
    """The y a climber's feet reach, stepping forward one cell at a time and up one when the cell
    ahead is a tread they can mount. Stops when the cell ahead is clear, when it is a full block
    no player steps up onto, or when the cell above it leaves no headroom."""
    x, y, z = start
    dx, _, dz = facing.step
    while mountable(grid, (x + dx, y, z + dz)) and not occupied(grid, (x + dx, y + 1, z + dz)):
        x, y, z = x + dx, y + 1, z + dz
    return y


def storey(rise: int, facing: Direction) -> Flight:
    """A lower floor, a landing at the upper floor course, and the region the flight fills.

    The landing begins one cell beyond the top tread, so the flight itself is what has to reach
    it. Nothing is cut and no headroom is carved: `stair_run` writes its own region and no more.
    """
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    b.fill(LOW, 0, LOW, HIGH, 0, HIGH, "oak_planks")
    near, far = 2, rise + 1
    if facing in (Direction.SOUTH, Direction.NORTH):
        region = Region.corners((CROSS, 1, near), (CROSS, rise, far))
    else:
        region = Region.corners((near, 1, CROSS), (far, rise, CROSS))
    if facing is Direction.SOUTH:
        b.fill(LOW, rise, far + 1, HIGH, rise, HIGH, "spruce_planks")
        start = Cell(CROSS, 1, near - 1)
    elif facing is Direction.NORTH:
        b.fill(LOW, rise, LOW, HIGH, rise, near - 1, "spruce_planks")
        start = Cell(CROSS, 1, far + 1)
    elif facing is Direction.EAST:
        b.fill(far + 1, rise, LOW, HIGH, rise, HIGH, "spruce_planks")
        start = Cell(near - 1, 1, CROSS)
    else:
        b.fill(LOW, rise, LOW, near - 1, rise, HIGH, "spruce_planks")
        start = Cell(far + 1, 1, CROSS)
    return Flight(Built(grid, b), region, start)


@pytest.mark.parametrize("rise", RISES)
@pytest.mark.parametrize("facing", HORIZONTAL, ids=lambda value: str(value))
def test_a_climber_walking_the_flight_arrives_on_the_upper_storey(
    rise: int, facing: Direction
) -> None:
    flight = storey(rise, facing)

    stair_run(flight.built.b, flight.region, STAIRS, facing=facing)

    assert top_of_climb(flight.built.grid, flight.start, facing) == rise + 1


def test_the_flight_p2_shipped_stops_one_riser_short() -> None:
    rise = 4
    flight = storey(rise, Direction.SOUTH)
    for step in range(rise - 1):
        flight.built.b.set_block(CROSS, 1 + step, 2 + step, "spruce_stairs[facing=south]")
        for under in range(1, 1 + step):
            flight.built.b.set_block(CROSS, under, 2 + step, "spruce_planks")
    flight.built.b.set_block(CROSS, rise, rise + 1, "spruce_planks")

    assert top_of_climb(flight.built.grid, flight.start, Direction.SOUTH) == rise


def test_the_gate_houses_own_numbers_give_four_treads_ending_in_the_upper_floor() -> None:
    rise = UPPER - GROUND
    flight = storey(rise, Direction.SOUTH)

    stair_run(flight.built.b, flight.region, STAIRS, facing=Direction.SOUTH)

    treads = [
        cell for cell, state in flight.built.grid.blocks() if state.name == BlockState(STAIR).name
    ]
    assert len(treads) == rise == 4
    assert max(cell.y for cell in treads) == flight.region.max.y == UPPER


@pytest.mark.parametrize("facing", HORIZONTAL, ids=lambda value: str(value))
def test_every_tread_carries_the_direction_of_travel(facing: Direction) -> None:
    flight = storey(4, facing)

    stair_run(flight.built.b, flight.region, "spruce_stairs", facing=facing)

    treads = [state for _, state in flight.built.grid.blocks() if state.name.endswith("stairs")]
    assert len(treads) == 4
    assert {state.get("facing") for state in treads} == {str(facing)}


def test_a_run_that_does_not_match_the_rise_is_refused_with_both_numbers() -> None:
    flight = storey(4, Direction.SOUTH)
    short = Region.corners((CROSS, 1, 2), (CROSS, 4, 4))

    with pytest.raises(BadRun) as caught:
        stair_run(flight.built.b, short, STAIRS, facing=Direction.SOUTH)

    assert "3" in str(caught.value)
    assert "4" in str(caught.value)


def test_a_flight_that_travels_up_or_down_is_refused() -> None:
    flight = storey(4, Direction.SOUTH)

    with pytest.raises(BadRun):
        stair_run(flight.built.b, flight.region, STAIRS, facing=Direction.UP)


def test_a_flight_of_full_blocks_is_refused_naming_the_block() -> None:
    flight = storey(4, Direction.SOUTH)

    with pytest.raises(BadRun) as caught:
        stair_run(flight.built.b, flight.region, "cobblestone", facing=Direction.SOUTH)

    assert "cobblestone" in str(caught.value)


def test_the_stringer_fills_the_mass_under_each_tread_and_nothing_else() -> None:
    flight = storey(4, Direction.SOUTH)

    stair_run(flight.built.b, flight.region, STAIRS, facing=Direction.SOUTH)

    placed_cells = dict(flight.built.grid.blocks())
    for step in range(4):
        tread_y, z = 1 + step, 2 + step
        assert placed_cells[Cell(CROSS, tread_y, z)].name.endswith("spruce_stairs")
        for y in range(flight.region.min.y, tread_y):
            assert placed_cells[Cell(CROSS, y, z)] == BlockState("spruce_planks")


def test_a_set_that_declares_no_secondary_role_leaves_the_underside_open() -> None:
    flight = storey(4, Direction.SOUTH)

    stair_run(flight.built.b, flight.region, "spruce_stairs", facing=Direction.SOUTH)

    written = {cell for cell in dict(flight.built.grid.blocks()) if cell in flight.region}
    assert written == {Cell(CROSS, 1 + step, 2 + step) for step in range(4)}


def test_an_explicit_stringer_overrides_a_declared_secondary_role() -> None:
    flight = storey(4, Direction.SOUTH)

    stair_run(flight.built.b, flight.region, STAIRS, facing=Direction.SOUTH, stringer="cobblestone")

    assert flight.built.grid.get_block(CROSS, 1, 3) == BlockState("cobblestone")


@pytest.mark.parametrize("rise", RISES)
@pytest.mark.parametrize("facing", HORIZONTAL, ids=lambda value: str(value))
def test_a_flight_writes_no_cell_outside_its_own_region(rise: int, facing: Direction) -> None:
    flight = storey(rise, facing)
    before = {(event.x, event.y, event.z) for event in flight.built.grid.events}

    stair_run(flight.built.b, flight.region, STAIRS, facing=facing)

    after = {(event.x, event.y, event.z) for event in flight.built.grid.events}
    assert all(cell in flight.region for cell in after - before)


def test_an_interior_wall_fills_its_region_and_nothing_else(built: Built) -> None:
    region = Region.corners((3, 1, 3), (3, 4, 8))
    before = set(dict(built.grid.blocks()))

    interior_wall(built.b, region, "oak_planks")

    after = dict(built.grid.blocks())
    for cell in region.cells():
        assert after[cell] == BlockState("oak_planks")
    assert set(after) - before == set(region.cells()) - before


def test_an_interior_wall_as_thick_as_it_is_long_is_refused_naming_the_footprint(
    built: Built,
) -> None:
    with pytest.raises(NotAPartition) as caught:
        interior_wall(built.b, Region.sized((2, 1, 2), width=3, height=3, length=3), "oak_planks")

    assert "3" in str(caught.value)


def test_a_ladder_hangs_every_rung_on_the_wall_behind_it(built: Built) -> None:
    region = Region.corners((WALL_X + 1, 1, 4), (WALL_X + 1, 5, 4))

    ladder(built.b, region, facing=Direction.EAST)

    placed_cells = dict(built.grid.blocks())
    for cell in region.cells():
        assert placed_cells[cell] == BlockState.parse("ladder[facing=east]")


def test_a_ladder_with_a_gap_in_the_wall_behind_it_is_refused_naming_the_cell(
    built: Built,
) -> None:
    built.b.set_block(WALL_X, 3, 4, "air")

    with pytest.raises(NoSupport) as caught:
        ladder(
            built.b, Region.corners((WALL_X + 1, 1, 4), (WALL_X + 1, 5, 4)), facing=Direction.EAST
        )

    assert "(0, 3, 4)" in str(caught.value)


def test_a_ladder_wider_than_one_cell_is_refused(built: Built) -> None:
    with pytest.raises(BadRun):
        ladder(built.b, Region.corners((1, 1, 4), (2, 5, 4)), facing=Direction.EAST)


def test_the_structural_primitives_leave_their_own_names_on_their_cells(built: Built) -> None:
    flight = storey(4, Direction.SOUTH)
    stair_run(flight.built.b, flight.region, STAIRS, facing=Direction.SOUTH)
    interior_wall(built.b, Region.corners((3, 1, 3), (3, 4, 8)), "oak_planks")
    ladder(built.b, Region.corners((WALL_X + 1, 1, 6), (WALL_X + 1, 5, 6)), facing=Direction.EAST)

    assert labels_at(built, (3, 2, 5)) == ["interior_wall"]
    assert labels_at(built, (WALL_X + 1, 2, 6)) == ["ladder"]
    assert labels_at(flight.built, (CROSS, 2, 3)) == ["stair_run"]


def cottage(b: BuildContext) -> None:
    stone = MaterialSet.of("cobblestone", secondary="mossy_cobblestone")
    b.fill(0, 0, 0, 9, 0, 9, "oak_planks")
    b.fill(0, 5, 0, 9, 5, 9, "oak_planks")
    for y in (1, 2, 3, 4, 6, 7, 8):
        for x in range(10):
            for z in range(10):
                if x in (0, 9) or z in (0, 9):
                    b.set_block(x, y, z, stone.pick(b.rng))
    b.fill(0, 9, 0, 9, 9, 9, "oak_planks")
    b.fill(4, 5, 2, 4, 5, 5, "air")
    interior_wall(b, Region.corners((6, 1, 1), (6, 4, 8)), "oak_planks")
    stair_run(
        b,
        Region.corners((4, 1, 2), (4, 5, 6)),
        MaterialSet.of("spruce_stairs", secondary="spruce_planks"),
        facing=Direction.SOUTH,
    )
    ladder(b, Region.corners((8, 6, 1), (8, 8, 1)), facing=Direction.SOUTH)
    light(b, (2, 4, 2), "lantern[hanging=true]")
    place(b, (1, 3, 5), "oak_wall_sign", facing=Direction.EAST)


def test_a_two_storey_cottage_in_these_primitives_builds_and_finalizes() -> None:
    grid = run_blueprint(Blueprint(path=Path("<cottage>"), build=cottage), seed=1)

    final = finalize(grid)

    treads = [state for _, state in final.blocks() if state.name.endswith("spruce_stairs")]
    assert len(treads) == 5
    assert all(state.get("shape") is not None for state in treads)
