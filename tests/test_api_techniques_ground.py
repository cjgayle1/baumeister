"""What `apron` guarantees: the turf is a ring outside the footprint and never inside it, the
subsoil is exactly the courses under the whole apron, the path is exactly its strip from the face
to the edge, and the whole thing is a fraction of what the early cottage's author laid.

No property-testing library is installed, so each property is a loop over a hand-built spread:
the sheet's shell at four margins, three depths, each of the four path faces, two path widths on
an odd and an even face, a bare block, one below the origin, and the cottage's own plinth
footprint held against the author's `ground`.
"""

import random
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.massing import hollow_box
from baumeister.api.materials import MaterialSet
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.techniques.ground import BadApron, apron
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from fixtures import cottage_early

SEED: Final = 1
WALL: Final = "cobblestone"
SHELL: Final = Region.sized((0, 0, 0), width=13, height=5, length=7)
EVEN: Final = Region.sized((0, 0, 0), width=12, height=5, length=6)
NEGATIVE: Final = Region.corners((-20, -9, -30), (-8, -5, -24))
SOD: Final = MaterialSet.of("grass_block", secondary="dirt", trim="dirt_path")
TURF: Final = "minecraft:grass_block"
SUBSOIL: Final = "minecraft:dirt"
PATH: Final = "minecraft:dirt_path"


class Built(NamedTuple):
    grid: Grid
    b: BuildContext
    prepared: int


def shelled(shell: Region = SHELL, seed: int = SEED) -> Built:
    grid = Grid()
    b = BuildContext(grid, random.Random(seed), default_registry())
    hollow_box(b, shell, WALL)
    return Built(grid, b, len(grid.events))


def written(place: Built) -> dict[Cell, BlockState]:
    return {
        Cell(event.x, event.y, event.z): place.grid.get_block(event.x, event.y, event.z)
        for event in place.grid.events[place.prepared :]
    }


class Apron(NamedTuple):
    shell: Region
    margin: int = 2
    depth: int = 1
    path: Direction | None = None
    path_width: int = 3


APRONS: Final = (
    Apron(SHELL, margin=0),
    Apron(SHELL, margin=1),
    Apron(SHELL, margin=2),
    Apron(SHELL, margin=4),
    Apron(SHELL, depth=0),
    Apron(SHELL, depth=2),
    *(Apron(SHELL, path=face) for face in HORIZONTAL),
    Apron(SHELL, path=Direction.SOUTH, path_width=1),
    Apron(SHELL, path=Direction.EAST, path_width=1),
    Apron(EVEN, path=Direction.SOUTH, path_width=3),
    Apron(EVEN, path=Direction.EAST, path_width=1),
    Apron(NEGATIVE, path=Direction.WEST),
)


class Parts(NamedTuple):
    turf: frozenset[Cell]
    subsoil: frozenset[Cell]
    path: frozenset[Cell]


def parts_of(spec: Apron) -> Parts:
    """The apron's cells written out: the footprint at grade, the outer box `margin` cells wider
    on x and z, the ring between them, the courses under the outer box, and the path strip from
    one cell outside the face to the outer edge, centred on the face and rounding toward the
    face's low end."""
    shell, margin, depth = spec.shell, spec.margin, spec.depth
    grade = shell.min.y
    inside = {
        (x, z)
        for x in range(shell.min.x, shell.max.x + 1)
        for z in range(shell.min.z, shell.max.z + 1)
    }
    outer = {
        (x, z)
        for x in range(shell.min.x - margin, shell.max.x + margin + 1)
        for z in range(shell.min.z - margin, shell.max.z + margin + 1)
    }
    turf = frozenset(Cell(x, grade, z) for x, z in outer - inside)
    subsoil = frozenset(Cell(x, y, z) for x, z in outer for y in range(grade - depth, grade))
    path: set[Cell] = set()
    if spec.path is not None:
        width = spec.path_width
        if spec.path in (Direction.NORTH, Direction.SOUTH):
            first = shell.min.x + (shell.width - width) // 2
            columns = range(first, first + width)
            rows = (
                range(shell.max.z + 1, shell.max.z + margin + 1)
                if spec.path is Direction.SOUTH
                else range(shell.min.z - margin, shell.min.z)
            )
            path = {Cell(x, grade, z) for x in columns for z in rows}
        else:
            first = shell.min.z + (shell.length - width) // 2
            rows = range(first, first + width)
            columns = (
                range(shell.max.x + 1, shell.max.x + margin + 1)
                if spec.path is Direction.EAST
                else range(shell.min.x - margin, shell.min.x)
            )
            path = {Cell(x, grade, z) for x in columns for z in rows}
    return Parts(turf, subsoil, frozenset(path))


def apply(place: Built, spec: Apron) -> Region:
    return apron(
        place.b,
        spec.shell,
        SOD,
        margin=spec.margin,
        depth=spec.depth,
        path=spec.path,
        path_width=spec.path_width,
    )


def spec_id(spec: Apron) -> str:
    face = spec.path or "nopath"
    return f"m{spec.margin}-d{spec.depth}-{face}-w{spec.path_width}-{spec.shell.width}"


@pytest.mark.parametrize("spec", APRONS, ids=spec_id)
def test_an_apron_is_the_turf_subsoil_and_path_the_table_describes_and_nothing_else(
    spec: Apron,
) -> None:
    place = shelled(spec.shell)
    parts = parts_of(spec)

    returned = apply(place, spec)

    lit = written(place)
    assert set(lit) == parts.turf | parts.subsoil | parts.path
    for cell in parts.turf - parts.path:
        assert lit[cell].name == TURF, cell
    for cell in parts.subsoil:
        assert lit[cell].name == SUBSOIL, cell
    for cell in parts.path:
        assert lit[cell].name == PATH, cell
        assert cell in parts.turf
    for cell in spec.shell.cells():
        assert cell not in lit
    grade = spec.shell.min.y
    assert returned == Region.corners(
        (spec.shell.min.x - spec.margin, grade - spec.depth, spec.shell.min.z - spec.margin),
        (spec.shell.max.x + spec.margin, grade, spec.shell.max.z + spec.margin),
    )
    assert all(cell in returned for cell in lit)


def test_with_no_depth_nothing_is_written_under_grade() -> None:
    place = shelled()

    apply(place, Apron(SHELL, depth=0))

    assert all(cell.y == SHELL.min.y for cell in written(place))


def test_a_bare_block_lays_all_three_parts_in_it() -> None:
    place = shelled()
    parts = parts_of(Apron(SHELL, path=Direction.SOUTH))

    apron(place.b, SHELL, "dirt", path=Direction.SOUTH)

    lit = written(place)
    assert set(lit) == parts.turf | parts.subsoil | parts.path
    assert {state.name for state in lit.values()} == {SUBSOIL}


def test_the_path_is_the_path_width_the_call_asks_for_and_no_wider() -> None:
    for width in (1, 2, 3, 5):
        place = shelled()

        apply(place, Apron(SHELL, path=Direction.SOUTH, path_width=width))

        path = {cell for cell, state in written(place).items() if state.name == PATH}
        assert len({cell.x for cell in path}) == width, width
        assert len({cell.z for cell in path}) == 2, width


def test_every_cell_an_apron_writes_is_labelled_with_what_wrote_it() -> None:
    """The subsoil is a box and goes through `box`. The turf and the path are a ring and a run
    with the ground in front of a threshold left out of them, which no primitive draws, so the
    technique draws them and its own name is on them."""
    place = shelled()

    apply(place, Apron(SHELL, path=Direction.SOUTH))

    labels = {event.label for event in place.grid.events[place.prepared :]}
    assert labels == {"box", "apron"}


@pytest.mark.parametrize(
    ("spec", "named"),
    [
        (Apron(SHELL, margin=-1), "-1"),
        (Apron(SHELL, depth=-2), "-2"),
        (Apron(SHELL, path=Direction.SOUTH, path_width=0), "path_width is 0"),
        (Apron(SHELL, path=Direction.UP), "north, east, south, west"),
        (Apron(SHELL, margin=0, path=Direction.SOUTH), "margin 0"),
        (Apron(SHELL, path=Direction.EAST, path_width=8), "8 wide"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_an_apron_that_cannot_be_laid_is_refused_naming_the_value(spec: Apron, named: str) -> None:
    place = shelled()

    with pytest.raises(BadApron) as caught:
        apply(place, spec)

    assert named in str(caught.value)
    assert written(place) == {}


def test_a_weighted_turf_draws_per_cell_and_differs_between_seeds() -> None:
    sod = MaterialSet.of([("grass_block", 3), ("coarse_dirt", 1)], secondary="dirt")

    def run(seed: int) -> dict[Cell, BlockState]:
        place = shelled(seed=seed)
        apron(place.b, SHELL, sod)
        return written(place)

    assert run(1) == run(1)
    assert run(1) != run(2)
    assert {state.name for state in run(1).values()} == {
        TURF,
        "minecraft:coarse_dirt",
        SUBSOIL,
    }


def test_the_technique_lays_a_third_of_what_the_early_cottage_author_laid_and_only_there() -> None:
    """The author's `ground` is a 23 by 19 pad of dirt two courses deep, turf over the whole of
    it, a path and the plinth. The apron over the plinth's footprint at grade writes only cells
    the author's ground wrote, and fewer than a third as many."""
    theirs = Grid()
    cottage_early.ground(BuildContext(theirs, random.Random(SEED), default_registry()))
    authors = {Cell(event.x, event.y, event.z) for event in theirs.events}
    ours = Grid()
    b = BuildContext(ours, random.Random(SEED), default_registry())
    footprint = Region.corners(
        (cottage_early.PLINTH.min.x, cottage_early.GRADE, cottage_early.PLINTH.min.z),
        (cottage_early.PLINTH.max.x, cottage_early.GRADE, cottage_early.PLINTH.max.z),
    )

    apron(b, footprint, cottage_early.SOD, path=Direction.SOUTH)

    mine = {Cell(event.x, event.y, event.z) for event in ours.events}
    assert mine <= authors
    assert len(mine) * 3 < len(authors)


def test_apron_is_exported_from_the_api_under_its_own_name() -> None:
    assert "apron" in api.__all__
    assert api.apron.__name__ == "apron"
    assert api.entry("apron").kind is api.Kind.TECHNIQUE
    assert "BadApron" in api.__all__


DOOR_BAY: Final = Region.corners((5, 1, 6), (7, 2, 6))
"""A threshold in the shell's south wall, standing on the ground the apron would have turfed."""
WIDE_PATH: Final = 5
"""Wider than the bay, so the path is cut back at the threshold and still reaches the edge."""


def shadow_of(shell: Region, bay: Region, margin: int) -> set[tuple[int, int]]:
    return {
        (x, shell.max.z + step)
        for x in range(bay.min.x, bay.max.x + 1)
        for step in range(1, margin + 1)
    }


def test_an_apron_keeps_the_turf_and_the_path_off_the_ground_in_front_of_a_bay() -> None:
    place = shelled()
    spec = Apron(SHELL, path=Direction.SOUTH, path_width=WIDE_PATH)
    parts = parts_of(spec)
    shadowed = shadow_of(SHELL, DOOR_BAY, spec.margin)

    apron(
        place.b,
        SHELL,
        SOD,
        margin=spec.margin,
        depth=spec.depth,
        path=spec.path,
        path_width=spec.path_width,
        reserve=DOOR_BAY,
    )

    lit = written(place)
    at_grade = {cell for cell in parts.turf | parts.path if (cell.x, cell.z) not in shadowed}
    assert at_grade
    assert set(lit) == at_grade | parts.subsoil
    assert {cell for cell, state in lit.items() if state.name == PATH}
    assert all((cell.x, cell.z) not in shadowed for cell in lit if cell.y == SHELL.min.y)


def test_the_subsoil_is_laid_under_a_bay_regardless_so_nothing_floats() -> None:
    place = shelled()
    spec = Apron(SHELL, depth=2)
    shadowed = shadow_of(SHELL, DOOR_BAY, spec.margin)

    apron(place.b, SHELL, SOD, margin=spec.margin, depth=spec.depth, reserve=[DOOR_BAY])

    under = {(cell.x, cell.z) for cell in written(place) if cell.y < SHELL.min.y}
    assert shadowed <= under


def test_an_apron_refuses_a_bay_standing_in_none_of_the_walls() -> None:
    place = shelled()
    elsewhere = Region.corners((5, 1, 3), (7, 2, 3))

    with pytest.raises(BadApron) as caught:
        apron(place.b, SHELL, SOD, reserve=elsewhere)

    message = str(caught.value)
    assert "is not in" in message
    assert str(elsewhere.size) in message
    assert "reserve the opening's own cells in the wall being dressed" in message
    assert written(place) == {}
