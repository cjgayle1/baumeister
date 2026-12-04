"""What the eight massing primitives guarantee, and the hut they were written to build.

Four parts. The shared invariants run over all eight through a parametrised list, so a ninth
primitive added later inherits them: one label per cell, one draw per cell, no cell written
twice, the returned region is the bounds of what was written. Then the guarantee each primitive
carries on its own, stated over the hand-built spread of shapes a primitive actually meets, the
way `tests/test_api_region.py` and `tests/test_finalize_stairs.py` state theirs, because no
property-testing library is installed and none is being added. Then the refusals. Then the hut,
which is the step's done-condition: the P2 building, cell for cell, with a raw count of zero.

The draw count is the invariant that would be expensive to find later, so it is asserted by
counting against a parallel generator at the same seed rather than by eyeballing output, exactly
as `tests/test_api_materials.py` does one layer down.
"""

import random
from collections.abc import Callable
from pathlib import Path
from typing import Final, NamedTuple

import pytest

from baumeister.api.errors import BadRegion
from baumeister.api.massing import (
    beam,
    box,
    carve,
    ceiling,
    floor,
    frame,
    hollow_box,
    pillar,
    walls,
)
from baumeister.api.materials import MaterialSet, Role
from baumeister.api.region import Region
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext, load_blueprint, run_blueprint
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from baumeister.registry.errors import UnknownBlock

Primitive = Callable[..., Region]

SOLIDS: Final[tuple[Primitive, ...]] = (box, pillar, beam)
THICK: Final[tuple[Primitive, ...]] = (hollow_box, walls, floor, ceiling, frame)
MASSING: Final[tuple[Primitive, ...]] = (*SOLIDS, *THICK)

CUBE: Final = Region.sized((0, 0, 0), width=5, height=5, length=5)
"""The one shape every primitive accepts, refusals included: a pillar and a beam both pass it."""

FLAT_X: Final = Region.sized((0, 0, 0), width=1, height=4, length=4)
FLAT_Y: Final = Region.sized((0, 0, 0), width=4, height=1, length=4)
FLAT_Z: Final = Region.sized((0, 0, 0), width=4, height=4, length=1)
NEGATIVE: Final = Region.corners((-5, -3, -9), (-1, -1, -4))
SINGLE: Final = Region.sized((3, 4, 5), width=1, height=1, length=1)
TALL: Final = Region.sized((0, 0, 0), width=2, height=9, length=2)
LONG: Final = Region.sized((0, 0, 0), width=12, height=2, length=1)
ROOMY: Final = Region.sized((0, 0, 0), width=9, height=7, length=8)

SPREAD: Final = (CUBE, FLAT_X, FLAT_Y, FLAT_Z, NEGATIVE, SINGLE)
"""Every shape a plane or a shell has to survive, thin ones and negative coordinates included."""

STONE: Final = "cobblestone"
SPECKLED: Final = MaterialSet.of([("cobblestone", 4), ("andesite", 1)])

SEED: Final = 1
OVER_THICK: Final = 99

HUT: Final = Path("fixtures/hut.py")
HUT_SIZE: Final = (9, 5, 10)
HUT_CELLS: Final = 222
HUT_EVENTS: Final = 225
"""225 writes for 222 cells: the door's two halves and the pane sit on wall cells already laid."""

HUT_FIXED: Final = {
    "minecraft:oak_planks": 112,
    "minecraft:oak_stairs": 32,
    "minecraft:oak_fence": 6,
    "minecraft:oak_door": 2,
    "minecraft:glass_pane": 1,
}
HUT_ROUGH: Final = 69
"""Cobblestone and mossy cobblestone together. Which cell is which is the seed's business."""


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


def built(seed: int = SEED) -> Built:
    grid = Grid()
    return Built(grid, BuildContext(grid, random.Random(seed), default_registry()))


def placed(grid: Grid) -> dict[Cell, BlockState]:
    return dict(grid.blocks())


def advanced(count: int, seed: int = SEED) -> float:
    """The value a generator at `seed` reaches after exactly `count` draws."""
    generator = random.Random(seed)
    for _ in range(count):
        generator.random()
    return generator.random()


def call(
    primitive: Primitive, b: BuildContext, region: Region, materials: object = STONE
) -> Region:
    """One primitive over one region, with a thickness only where the primitive takes one."""
    if primitive in THICK:
        return primitive(b, region, materials, thickness=1)
    return primitive(b, region, materials)


def named(found: Primitive) -> str:
    return found.__name__


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_every_written_cell_carries_the_primitives_own_name(primitive: Primitive) -> None:
    grid, b = built()

    call(primitive, b, CUBE)

    assert grid.events
    assert {event.label for event in grid.events} == {primitive.__name__}


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_no_cell_is_written_twice(primitive: Primitive) -> None:
    grid, b = built()

    call(primitive, b, CUBE)

    cells = [Cell(event.x, event.y, event.z) for event in grid.events]
    assert len(cells) == len(set(cells))
    assert len(cells) == len(placed(grid))


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_exactly_one_draw_is_spent_per_written_cell(primitive: Primitive) -> None:
    grid, b = built()

    call(primitive, b, CUBE, SPECKLED)

    assert b.rng.random() == advanced(len(grid.events))


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_a_plain_palette_spends_the_same_draws_as_a_weighted_one(primitive: Primitive) -> None:
    plain, weighted = built(), built()

    call(primitive, plain.b, CUBE, STONE)
    call(primitive, weighted.b, CUBE, SPECKLED)

    assert plain.b.rng.random() == weighted.b.rng.random()


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_the_returned_region_is_the_bounds_of_what_was_written(primitive: Primitive) -> None:
    grid, b = built()

    written = call(primitive, b, CUBE)

    cells = list(placed(grid))
    lowest = Cell(min(c.x for c in cells), min(c.y for c in cells), min(c.z for c in cells))
    highest = Cell(max(c.x for c in cells), max(c.y for c in cells), max(c.z for c in cells))
    assert (written.min, written.max) == (lowest, highest)
    assert all(cell in written for cell in cells)


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_cells_are_written_in_region_order(primitive: Primitive) -> None:
    grid, b = built()

    call(primitive, b, CUBE)

    written = [Cell(event.x, event.y, event.z) for event in grid.events]
    kept = set(written)
    assert written == [cell for cell in CUBE.cells() if cell in kept]


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_a_bare_string_a_block_state_and_a_material_set_all_build_the_same(
    primitive: Primitive,
) -> None:
    from_string, from_state, from_set = built(), built(), built()

    call(primitive, from_string.b, CUBE, "cobblestone")
    call(primitive, from_state.b, CUBE, BlockState("cobblestone"))
    call(primitive, from_set.b, CUBE, MaterialSet.of("cobblestone"))

    assert placed(from_string.grid) == placed(from_state.grid) == placed(from_set.grid)


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_the_same_seed_repeats_the_grid_and_another_seed_does_not(primitive: Primitive) -> None:
    same, twin, other = built(SEED), built(SEED), built(SEED + 1)

    call(primitive, same.b, CUBE, SPECKLED)
    call(primitive, twin.b, CUBE, SPECKLED)
    call(primitive, other.b, CUBE, SPECKLED)

    assert placed(same.grid) == placed(twin.grid)
    assert placed(same.grid) != placed(other.grid)


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_role_draws_from_the_named_role_and_falls_back_when_it_was_not_declared(
    primitive: Primitive,
) -> None:
    materials = MaterialSet.of("cobblestone", trim="andesite")
    trimmed, accented = built(), built()

    primitive(trimmed.b, CUBE, materials, role=Role.TRIM)
    primitive(accented.b, CUBE, materials, role=Role.ACCENT)

    assert set(placed(trimmed.grid).values()) == {BlockState("andesite")}
    assert set(placed(accented.grid).values()) == {BlockState("andesite")}


@pytest.mark.parametrize("primitive", MASSING, ids=named)
def test_a_block_that_is_not_in_the_drop_fails_at_the_authors_call(primitive: Primitive) -> None:
    _, b = built()

    with pytest.raises(UnknownBlock):
        call(primitive, b, CUBE, "cobblestone_but_mossier")


def test_carve_is_box_with_air_but_for_the_label() -> None:
    """The property that keeps the frozen fixtures frozen: same cells, same states, same draws
    from the seed, and the generator left in the same state, so only the label on the air events
    differs. `carve` is unregistered, so called from a test its label is None, which is what an
    author who imports it writes with too."""
    through_box, through_carve = built(), built()

    carved_by_box = box(through_box.b, CUBE, "air")
    carved = carve(through_carve.b, CUBE)

    assert carved == carved_by_box == CUBE
    assert [(event.x, event.y, event.z, event.state) for event in through_box.grid.events] == [
        (event.x, event.y, event.z, event.state) for event in through_carve.grid.events
    ]
    assert {event.label for event in through_box.grid.events} == {"box"}
    assert {event.label for event in through_carve.grid.events} == {None}
    assert through_box.b.rng.random() == through_carve.b.rng.random()


def test_box_fills_the_region_and_writes_nothing_outside_it() -> None:
    for region in SPREAD:
        grid, b = built()

        written = box(b, region, STONE)

        assert set(placed(grid)) == set(region.cells())
        assert written == region


def test_hollow_box_fills_every_face_and_leaves_the_inside_air() -> None:
    for thickness in (1, 2):
        grid, b = built()

        written = hollow_box(b, ROOMY, STONE, thickness=thickness)

        inside = set(ROOMY.inset(thickness).cells())
        assert set(placed(grid)) == set(ROOMY.cells()) - inside
        assert written == ROOMY


def test_walls_leave_the_interior_air_at_full_height_and_fill_all_four_sides() -> None:
    region = Region.sized((0, 0, 0), width=9, height=4, length=8)
    for thickness in (1, 2):
        grid, b = built()

        written = walls(b, region, STONE, thickness=thickness)

        interior = set(region.inset(thickness, y=0).cells())
        assert set(placed(grid)) == set(region.cells()) - interior
        assert written == region
        for course in range(region.min.y, region.max.y + 1):
            for corner in ((0, course, 0), (8, course, 0), (0, course, 7), (8, course, 7)):
                assert Cell(*corner) in placed(grid)


def test_floor_is_the_bottom_courses_and_the_course_above_is_air() -> None:
    region = Region.sized((0, 0, 0), width=4, height=6, length=5)
    for thickness in (1, 2, 3):
        grid, b = built()

        written = floor(b, region, STONE, thickness=thickness)

        deck = {cell for cell in region.cells() if cell.y < region.min.y + thickness}
        assert set(placed(grid)) == deck
        assert written == Region.corners(
            region.min, (region.max.x, region.min.y + thickness - 1, region.max.z)
        )
        assert not any(cell.y >= region.min.y + thickness for cell in placed(grid))


def test_ceiling_is_the_top_courses_and_the_course_below_is_air() -> None:
    region = Region.sized((0, 0, 0), width=4, height=6, length=5)
    for thickness in (1, 2, 3):
        grid, b = built()

        written = ceiling(b, region, STONE, thickness=thickness)

        lid = {cell for cell in region.cells() if cell.y > region.max.y - thickness}
        assert set(placed(grid)) == lid
        assert written == Region.corners(
            (region.min.x, region.max.y - thickness + 1, region.min.z), region.max
        )
        assert not any(cell.y <= region.max.y - thickness for cell in placed(grid))


def test_frame_at_thickness_one_writes_exactly_the_twelve_edges() -> None:
    for region in (CUBE, NEGATIVE, ROOMY):
        grid, b = built()

        written = frame(b, region, STONE, thickness=1)

        edges = {cell for edge in region.edges() for cell in edge.cells()}
        assert set(placed(grid)) == edges
        assert written == region


def test_a_thicker_frame_reaches_in_from_the_edges_and_leaves_the_panels_open() -> None:
    grid, b = built()

    frame(b, ROOMY, STONE, thickness=2)

    written = set(placed(grid))
    assert Cell(1, 1, 1) in written
    assert Cell(2, 2, 2) not in written
    assert not any(cell.x in (4, 5) and cell.y == 3 for cell in written)


def test_pillar_and_beam_fill_what_they_are_given() -> None:
    for primitive, region in ((pillar, TALL), (beam, LONG)):
        grid, b = built()

        written = primitive(b, region, STONE)

        assert set(placed(grid)) == set(region.cells())
        assert written == region


@pytest.mark.parametrize("primitive", THICK, ids=named)
@pytest.mark.parametrize("thickness", [0, -1])
def test_a_thickness_below_one_is_refused_naming_the_primitive_and_the_value(
    primitive: Primitive, thickness: int
) -> None:
    grid, b = built()

    with pytest.raises(BadRegion) as caught:
        primitive(b, CUBE, STONE, thickness=thickness)

    message = str(caught.value)
    assert primitive.__name__ in message
    assert str(thickness) in message
    assert len(grid.events) == 0


@pytest.mark.parametrize("primitive", THICK, ids=named)
def test_a_thickness_past_the_half_span_fills_solid_rather_than_raising(
    primitive: Primitive,
) -> None:
    grid, b = built()

    primitive(b, CUBE, STONE, thickness=OVER_THICK)

    assert set(placed(grid)) == set(CUBE.cells())


def test_a_pillar_lying_down_is_refused_naming_the_sizes() -> None:
    _, b = built()

    with pytest.raises(BadRegion) as caught:
        pillar(b, LONG, STONE)

    message = str(caught.value)
    assert "pillar" in message
    assert "12" in message


def test_a_beam_standing_up_is_refused_naming_the_sizes() -> None:
    _, b = built()

    with pytest.raises(BadRegion) as caught:
        beam(b, TALL, STONE)

    message = str(caught.value)
    assert "beam" in message
    assert "9" in message


def test_a_cube_is_both_a_pillar_and_a_beam() -> None:
    for primitive in (pillar, beam):
        grid, b = built()

        primitive(b, CUBE, STONE)

        assert len(placed(grid)) == CUBE.volume


def test_the_hut_places_every_one_of_its_cells_through_a_primitive() -> None:
    grid = run_blueprint(load_blueprint(HUT), SEED)

    events = grid.events
    assert len(events) == HUT_EVENTS
    assert [event for event in events if event.label is None] == []
    assert {event.label for event in events} <= {found.__name__ for found in MASSING}


def test_the_hut_is_the_same_building_it_was_before_the_rewrite() -> None:
    grid = run_blueprint(load_blueprint(HUT), SEED)

    bounds = grid.bounds()
    assert bounds is not None
    assert bounds.size == HUT_SIZE
    assert len(grid) == HUT_CELLS

    counts: dict[str, int] = {}
    for _, state in grid.blocks():
        counts[state.name] = counts.get(state.name, 0) + 1
    assert {name: counts[name] for name in HUT_FIXED} == HUT_FIXED
    assert counts["minecraft:cobblestone"] + counts["minecraft:mossy_cobblestone"] == HUT_ROUGH
    assert len(counts) == len(HUT_FIXED) + 2
