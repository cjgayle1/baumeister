"""What `weather` guarantees about the grid it wrote.

The spread is a gable skin over a 13 by 7 box, a hip skin over a square one, a plain wall face
and the early cottage's own roof, at seeds 1 to 5. No property-testing library is installed and
none is being added, so a property here is a loop over that spread, as
`tests/test_api_postprocess.py` states its own.

Three of these carry the step. The share is exact: `round(chance * n)` candidates and no other
number, which is what `scatter` could not promise. The patches are real: at the same chance the
weathered cells fall into fewer connected pieces at `cluster=2` than at `cluster=0`, at every seed,
which is "moss rather than polka dots" as arithmetic. And the shape rule is `scatter`'s until
`reshape` says otherwise, asserted both ways.

The draw count is asserted with the counting generator `tests/test_api_postprocess.py` defines,
because the promise is a number.
"""

import random
from collections.abc import Callable, Iterable
from itertools import product
from typing import Final, NamedTuple

import pytest

from baumeister.api.massing import hollow_box
from baumeister.api.materials import MaterialSet
from baumeister.api.postprocess import NotAMaterialChange
from baumeister.api.region import Direction, Region
from baumeister.api.roofs import gable_roof, hip_roof
from baumeister.api.techniques.weathering import BadWeather, weather
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from fixtures import cottage_early
from tests.test_api_postprocess import Counting

BOX: Final = Region.sized((0, 0, 0), width=13, height=5, length=7)
SQUARE: Final = Region.sized((0, 0, 0), width=7, height=4, length=7)
WALL: Final = "cobblestone"
ROOF: Final = MaterialSet.of("oak_stairs", secondary="oak_planks", trim="oak_slab")
MOSS: Final = "moss_block"
MOSSY_STAIRS: Final = "mossy_stone_brick_stairs"
STAIRS: Final = "oak_stairs"
SEEDS: Final = tuple(range(1, 6))
CHANCES: Final = (0.1, 0.3, 0.5, 1.0)


class Built(NamedTuple):
    grid: Grid
    b: BuildContext
    region: Region
    """What `weather` is handed: the roof a primitive returned, or the wall face."""


def gabled(seed: int = 1, rng: random.Random | None = None) -> Built:
    grid = Grid()
    b = BuildContext(grid, rng or random.Random(seed), default_registry())
    hollow_box(b, BOX, WALL)
    return Built(grid, b, gable_roof(b, BOX, ROOF, ends=WALL))


def hipped(seed: int = 1) -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    hollow_box(b, SQUARE, WALL)
    return Built(grid, b, hip_roof(b, SQUARE, ROOF))


def walled(seed: int = 1) -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    hollow_box(b, BOX, WALL)
    return Built(grid, b, BOX.face(Direction.SOUTH))


SPREAD: Final[tuple[Callable[[int], Built], ...]] = (gabled, hipped, walled)


def snapshot(grid: Grid) -> dict[Cell, BlockState]:
    return dict(grid.blocks())


def changed(before: dict[Cell, BlockState], after: dict[Cell, BlockState]) -> set[Cell]:
    return {cell for cell in before | after if before.get(cell) != after.get(cell)}


def stairs_in(before: dict[Cell, BlockState], region: Region) -> set[Cell]:
    return {
        cell
        for cell, state in before.items()
        if cell in region and state.name == BlockState(STAIRS).name
    }


def components(cells: Iterable[Cell]) -> int:
    """How many 26-connected pieces the cells fall into."""
    left = set(cells)
    count = 0
    while left:
        count += 1
        queue = [left.pop()]
        while queue:
            cell = queue.pop()
            for dx, dy, dz in product((-1, 0, 1), repeat=3):
                near = Cell(cell.x + dx, cell.y + dy, cell.z + dz)
                if near in left:
                    left.remove(near)
                    queue.append(near)
    return count


@pytest.mark.parametrize("chance", CHANCES)
@pytest.mark.parametrize("seed", SEEDS)
def test_exactly_the_rounded_share_of_candidates_is_weathered(chance: float, seed: int) -> None:
    place = gabled(seed)
    before = snapshot(place.grid)
    candidates = stairs_in(before, place.region)

    weather(place.b, place.region, MOSS, chance=chance, find=STAIRS, reshape=True)

    weathered = changed(before, snapshot(place.grid))
    assert len(weathered) == round(chance * len(candidates))
    assert weathered <= candidates
    if chance == 1.0:
        assert weathered == candidates


@pytest.mark.parametrize("seed", SEEDS)
def test_with_a_find_only_the_stairs_change_and_the_ridge_and_ends_do_not(seed: int) -> None:
    place = gabled(seed)
    before = snapshot(place.grid)
    ridge = {cell for cell, state in before.items() if state.name == BlockState("oak_slab").name}
    ends = {
        cell
        for cell, state in before.items()
        if cell.y >= place.region.min.y and state.name == BlockState(WALL).name
    }

    weather(place.b, place.region, MOSS, chance=0.5, find=STAIRS, reshape=True)

    after = snapshot(place.grid)
    assert ridge and ends
    assert all(after[cell] == before[cell] for cell in ridge | ends)
    assert changed(before, after) <= stairs_in(before, place.region)


@pytest.mark.parametrize("build", SPREAD, ids=lambda build: build.__name__)
def test_a_mossy_stair_replacing_a_stair_keeps_its_facing_and_half(
    build: Callable[[int], Built],
) -> None:
    place = build(1)
    before = snapshot(place.grid)
    if not stairs_in(before, place.region):
        pytest.skip("no stairs on a wall face; the shape cases cover it")

    weather(place.b, place.region, MOSSY_STAIRS, chance=1.0, find=STAIRS)

    after = snapshot(place.grid)
    for cell in stairs_in(before, place.region):
        assert after[cell].name == BlockState(MOSSY_STAIRS).name
        assert after[cell].get("facing") == before[cell].get("facing"), cell
        assert after[cell].get("half") == before[cell].get("half"), cell


def test_a_full_block_in_a_stair_cell_is_refused_without_reshape_and_lands_with_it() -> None:
    refused = gabled()
    before = snapshot(refused.grid)
    with pytest.raises(NotAMaterialChange):
        weather(refused.b, refused.region, MOSS, chance=1.0, find=STAIRS)
    assert snapshot(refused.grid) == before

    landed = gabled()
    weather(landed.b, landed.region, MOSS, chance=1.0, find=STAIRS, reshape=True)
    after = snapshot(landed.grid)
    assert all(after[cell] == BlockState(MOSS) for cell in stairs_in(before, landed.region))


@pytest.mark.parametrize("seed", SEEDS)
def test_clustering_makes_fewer_patches_than_freckling_at_the_same_chance(seed: int) -> None:
    pieces: dict[int, int] = {}
    for cluster in (0, 2):
        place = gabled(seed)
        before = snapshot(place.grid)
        weather(place.b, place.region, MOSS, chance=0.3, cluster=cluster, find=STAIRS, reshape=True)
        pieces[cluster] = components(changed(before, snapshot(place.grid)))

    assert pieces[2] < pieces[0], pieces


@pytest.mark.parametrize("chance", CHANCES)
def test_weather_draws_one_value_per_candidate_and_one_more_per_weathered_cell(
    chance: float,
) -> None:
    rng = Counting(11)
    place = gabled(rng=rng)
    before = snapshot(place.grid)
    candidates = len(stairs_in(before, place.region))
    rng.draws = 0

    weather(place.b, place.region, MOSS, chance=chance, cluster=2, find=STAIRS, reshape=True)

    written = len(changed(before, snapshot(place.grid)))
    assert rng.draws == candidates + written


@pytest.mark.parametrize("build", SPREAD, ids=lambda build: build.__name__)
def test_nothing_outside_the_region_changes_and_the_same_seed_gives_the_same_cells(
    build: Callable[[int], Built],
) -> None:
    def run() -> tuple[Built, set[Cell]]:
        place = build(3)
        before = snapshot(place.grid)
        mosses = MaterialSet.of([MOSS, "mossy_cobblestone"])
        weather(place.b, place.region, mosses, chance=0.4, reshape=True)
        return place, changed(before, snapshot(place.grid))

    first, weathered = run()
    second, again = run()
    assert weathered == again
    assert weathered
    assert all(cell in first.region for cell in weathered)
    assert set(snapshot(first.grid)) == set(snapshot(second.grid)) == set(snapshot(build(3).grid))


@pytest.mark.parametrize("seed", SEEDS)
def test_every_weathered_cell_is_labelled_with_the_technique(seed: int) -> None:
    place = gabled(seed)
    prepared = len(place.grid.events)

    weather(place.b, place.region, MOSS, chance=0.3, find=STAIRS, reshape=True)

    assert {event.label for event in place.grid.events[prepared:]} == {"weather"}


@pytest.mark.parametrize(
    ("chance", "cluster", "named"),
    [(0.0, 1, "0.0"), (1.5, 1, "1.5"), (-0.2, 1, "-0.2"), (0.3, -1, "-1")],
)
def test_a_chance_or_a_cluster_that_could_weather_nothing_is_refused_naming_the_value(
    chance: float, cluster: int, named: str
) -> None:
    place = gabled()

    with pytest.raises(BadWeather) as caught:
        weather(place.b, place.region, MOSS, chance=chance, cluster=cluster)

    assert named in str(caught.value)


def test_weather_returns_the_region_it_was_given() -> None:
    place = gabled()

    assert weather(place.b, place.region, MOSS, chance=0.3, find=STAIRS, reshape=True) == (
        place.region
    )


def cottage_roof(seed: int) -> Built:
    """The early cottage's shell and roof as the author wrote them, with the vines the author's
    own loop hangs off the eaves, so the moss has the same things to leave alone."""
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    cottage_early.shell(b)
    roof = gable_roof(
        b, cottage_early.SHELL, cottage_early.ROOF, pitch=1, overhang=1, ends=cottage_early.GABLE
    )
    for x in range(0, 13, 3):
        b.set_block(x, roof.min.y - 1, -1, "vine[up=true]")
        b.set_block(x + 1, roof.min.y - 1, 9, "vine[up=true]")
    return Built(grid, b, roof)


@pytest.mark.parametrize("seed", SEEDS)
def test_the_technique_hides_the_early_cottage_authors_moss_loop(seed: int) -> None:
    """The author's loop over `roof.cells()` tested for "stairs" in the block name and placed
    moss; the technique over the same roof at the author's rates does the same and nothing else:
    only stairs change, the ridge, the vines and the gable ends are untouched, and every
    weathered cell is a full moss block where a stair was."""
    place = cottage_roof(seed)
    before = snapshot(place.grid)
    stairs = {
        cell for cell, state in before.items() if cell in place.region and "stairs" in state.name
    }
    kept = {cell for cell in before if cell not in stairs}

    weather(
        place.b,
        place.region,
        MOSS,
        chance=0.18,
        cluster=1,
        find=[str(state) for state in cottage_early.ROOF.blocks()],
        reshape=True,
    )

    after = snapshot(place.grid)
    weathered = changed(before, after)
    assert weathered
    assert weathered <= stairs
    assert all(after[cell] == before[cell] for cell in kept)
    assert all(after[cell] == BlockState(MOSS) for cell in weathered)
