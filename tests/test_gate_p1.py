"""The step 11 gate blueprint holds every state the finalizer owns, so the paste gate proves them.

Presence, not coordinates: the layout can move without this test changing.
"""

import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Final

import pytest
from typer.testing import CliRunner

from baumeister.block import BlockState
from baumeister.cli import app
from baumeister.events import PlacementEvent, read_events
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.run import (
    EVENTS_NAME,
    MANIFEST_NAME,
    PROMPT_NAME,
    SCHEMATIC_NAME,
    RunDirectory,
)
from baumeister.schematic import read_schematic, relative_cells
from conftest import FAKE_RENDERER, RENDER_SCRIPT_PATH

GATE: Final = Path(__file__).resolve().parent.parent / "fixtures" / "gate_p1.py"
ITERATION_NAME: Final = "iter_01"
FILES: Final = sorted((MANIFEST_NAME, PROMPT_NAME, EVENTS_NAME, SCHEMATIC_NAME, ITERATION_NAME))
LIMIT: Final = 20
OFFSETS: Final = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
PERPENDICULAR: Final = ({"north", "east"}, {"north", "west"}, {"south", "east"}, {"south", "west"})
SHAPES: Final = ("straight", "inner_left", "inner_right", "outer_left", "outer_right")
HALVES: Final = ("bottom", "top")
OWNED_BY_THE_FINALIZER: Final = ("north", "south", "east", "west", "up", "shape", "hinge")

FENCE: Final = "minecraft:oak_fence"
FENCE_GATE: Final = "minecraft:oak_fence_gate"
WALL: Final = "minecraft:cobblestone_wall"
PANE: Final = "minecraft:glass_pane"
BARS: Final = "minecraft:iron_bars"
STONE: Final = "minecraft:stone"
STAIRS: Final = "minecraft:oak_stairs"
DOOR: Final = "minecraft:oak_door"


@pytest.fixture(scope="module")
def fake_render() -> Iterator[None]:
    """`build` renders now, and this module is about the finalizer's states, not the pictures.

    Pointing the renderer at `tests/fake_renderer.py` keeps the module where it has always been:
    the fast lane, with no Node and no asset cache. Module scoped, because the run it builds is.
    """
    patch = pytest.MonkeyPatch()
    patch.setattr(RENDER_SCRIPT_PATH, (sys.executable, str(FAKE_RENDERER)))
    yield
    patch.undo()


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory, fake_render: None) -> RunDirectory:
    runs = tmp_path_factory.mktemp("gate") / "runs"
    result = CliRunner().invoke(app, ["build", str(GATE), "--runs", str(runs), "--seed", "7"])
    assert result.exit_code == 0, result.output
    lines = result.stdout.strip().splitlines()
    assert len(lines) > 1, result.output
    return RunDirectory(path=Path(lines[0]))


@pytest.fixture(scope="module")
def cells(run: RunDirectory) -> dict[Cell, BlockState]:
    return dict(read_schematic(run.schematic_path).blocks)


@pytest.fixture(scope="module")
def events(run: RunDirectory) -> tuple[PlacementEvent, ...]:
    return tuple(read_events(run.events_path))


def beside(cells: Mapping[Cell, BlockState], cell: Cell, side: str) -> BlockState | None:
    dx, dz = OFFSETS[side]
    return cells.get(Cell(cell.x + dx, cell.y, cell.z + dz))


def named(cells: Mapping[Cell, BlockState], name: str) -> list[tuple[Cell, BlockState]]:
    return [(cell, state) for cell, state in cells.items() if state.name == name]


def true_sides(state: BlockState) -> set[str]:
    return {side for side in OFFSETS if state.get(side) == "true"}


def connects_toward(cells: Mapping[Cell, BlockState], name: str, neighbour: str) -> bool:
    return any(
        (other := beside(cells, cell, side)) is not None and other.name == neighbour
        for cell, state in named(cells, name)
        for side in true_sides(state)
    )


def test_the_run_is_complete_and_fits_the_gate_box(
    run: RunDirectory, cells: dict[Cell, BlockState]
) -> None:
    size = read_schematic(run.schematic_path).size

    assert sorted(path.name for path in run.path.iterdir()) == FILES
    assert size.width <= LIMIT
    assert size.length <= LIMIT
    assert cells


def test_the_schematic_is_the_finalized_replay_of_the_events(
    cells: dict[Cell, BlockState], events: tuple[PlacementEvent, ...]
) -> None:
    grid = Grid()
    for event in events:
        grid.set_block(event.x, event.y, event.z, event.state, event.label)

    assert cells == relative_cells(finalize(grid))


def test_fences_form_a_corner_a_t_a_lone_post_and_a_run_through_a_gate(
    cells: dict[Cell, BlockState],
) -> None:
    fences = named(cells, FENCE)
    sides = [true_sides(state) for _, state in fences]

    assert any(found in PERPENDICULAR for found in sides)
    assert any(len(found) == 3 for found in sides)
    assert any(not found for found in sides)
    assert connects_toward(cells, FENCE, FENCE_GATE)


def test_walls_have_a_low_side_a_tall_side_and_a_post(cells: dict[Cell, BlockState]) -> None:
    walls = [state for _, state in named(cells, WALL)]
    sides = {state.get(side) for state in walls for side in OFFSETS}

    assert "low" in sides
    assert "tall" in sides
    assert any(state.get("up") == "true" for state in walls)


def test_a_pane_connects_to_a_wall_and_to_stone(cells: dict[Cell, BlockState]) -> None:
    assert connects_toward(cells, PANE, WALL)
    assert connects_toward(cells, PANE, STONE)


def test_iron_bars_connect_to_stone_and_to_a_wall(cells: dict[Cell, BlockState]) -> None:
    assert connects_toward(cells, BARS, STONE)
    assert connects_toward(cells, BARS, WALL)


def test_stairs_take_every_shape_at_both_halves(cells: dict[Cell, BlockState]) -> None:
    found = {(state.get("shape"), state.get("half")) for _, state in named(cells, STAIRS)}

    assert found >= {(shape, half) for shape in SHAPES for half in HALVES}


def test_the_double_door_has_both_hinges_and_the_uppers_match(
    cells: dict[Cell, BlockState],
) -> None:
    doors = named(cells, DOOR)
    lowers = [(cell, state) for cell, state in doors if state.get("half") == "lower"]
    uppers = [(cell, state) for cell, state in doors if state.get("half") == "upper"]

    assert {state.get("hinge") for _, state in lowers} == {"left", "right"}
    assert len(uppers) == len(lowers)
    for cell, upper in uppers:
        lower = cells[Cell(cell.x, cell.y - 1, cell.z)]
        assert lower.get("half") == "lower"
        assert upper.get("facing") == lower.get("facing")
        assert upper.get("hinge") == lower.get("hinge")


def test_the_events_leave_every_connection_to_the_finalizer(
    events: tuple[PlacementEvent, ...],
) -> None:
    connecting = [event.state for event in events if event.state.name in (FENCE, WALL, PANE)]

    assert connecting
    for state in connecting:
        assert not any(state.get(key) is not None for key in OWNED_BY_THE_FINALIZER), state
