"""The P2 gate fixtures build, are deterministic, and are the house the plan describes.

Properties and counts, never coordinates. The gate is a human hunt for planted defects, so no
test here opens a render of the defect twin, names a defect's cell, or asserts that a defect is
visible: a test that found the defects would replace the thing the gate is meant to measure. What
a machine can say is that both twins build through the CLI, that a seed changes only the moss,
that the house is cottage scale with two storeys and the eight-view default set, that the stair
sits where the section shows it, that every block is one the coverage sheet showed drawing right,
and that the twins differ in exactly as many cells as the defects touch.
"""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

import pytest
from typer.testing import CliRunner

from baumeister.block import BlockState
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.cli import app
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.pipeline import build_run
from baumeister.render import IMAGE_BUDGET_BYTES, IMAGE_SIDE
from baumeister.run import EVENTS_NAME, MANIFEST_NAME, PROMPT_NAME, SCHEMATIC_NAME
from baumeister.views import (
    Axis,
    BuildSpace,
    Section,
    Side,
    default_section,
    default_views,
    detect_levels,
)
from conftest import GOLDEN_SEED, FakeRenderer
from fixtures.coverage import subjects
from fixtures.gate_p2_house import GROUND, NORTH, ROOF_CUT, STAIR, UPPER

GridFactory = Callable[[str], Grid]

FIXTURES: Final = Path(__file__).resolve().parent.parent / "fixtures"
CLEAN: Final = FIXTURES / "gate_p2.py"
DEFECTS: Final = FIXTURES / "gate_p2_defects.py"
HOUSE: Final = FIXTURES / "gate_p2_house.py"
TWINS: Final = (CLEAN, DEFECTS)
ITERATION_NAME: Final = "iter_01"
FILES: Final = sorted((MANIFEST_NAME, PROMPT_NAME, EVENTS_NAME, SCHEMATIC_NAME, ITERATION_NAME))
VIEWS: Final = (
    "iso_045",
    "iso_135",
    "iso_225",
    "iso_315",
    "top",
    "cut_y04",
    "cut_y09",
    "sec_x09_e",
)
SIZE: Final = (17, 14, 16)
SIDE_LIMIT: Final = 30
"""The roadmap's size bound: about thirty blocks a side at the outside."""
OTHER_SEED: Final = 2
MOSS_FAMILY: Final = frozenset(("minecraft:cobblestone", "minecraft:mossy_cobblestone"))
BROKEN_FAMILIES: Final = ("bed", "sign", "bell", "chest", "banner", "decorated_pot")
"""What draws magenta or checkered at drop 26.2 (ledger D17). None of it may stand in the house."""
STAIR_NAME: Final = BlockState(name=STAIR).name
DEFECT_CELLS: Final = 10
"""How many finalized cells the five defects touch between them, counting what each one adds,
removes or flips and what the finalizer recomputes beside it. A count and never a cell."""
PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
TARGET_MS: Final = 10_000


def placed(grid: Grid) -> Mapping[Cell, BlockState]:
    return dict(grid.blocks())


def finalized(blueprint: Path, seed: int) -> Grid:
    return finalize(run_blueprint(load_blueprint(blueprint), seed))


def storeys(grid: Grid) -> list[tuple[int, int]]:
    return [(level.floor_y, level.cut_y) for level in detect_levels(grid).levels]


def tier_names() -> frozenset[str]:
    return frozenset(BlockState(name=name).name for name in subjects())


@pytest.mark.parametrize("twin", TWINS, ids=lambda path: path.stem)
def test_the_twin_builds_through_the_cli_and_leaves_a_complete_run(
    twin: Path, tmp_path: Path, fake_renderer: FakeRenderer
) -> None:
    runs = tmp_path / "runs"

    result = CliRunner().invoke(
        app, ["build", str(twin), "--runs", str(runs), "--seed", str(GOLDEN_SEED)]
    )

    assert result.exit_code == 0, result.output
    lines = result.stdout.strip().splitlines()
    run = Path(lines[0])
    assert sorted(path.name for path in run.iterdir()) == FILES
    assert tuple(Path(line).stem for line in lines[1:]) == VIEWS


@pytest.mark.parametrize("twin", TWINS, ids=lambda path: path.stem)
def test_the_twin_is_the_same_build_at_the_same_seed(twin: Path) -> None:
    once = placed(finalized(twin, GOLDEN_SEED))
    twice = placed(finalized(twin, GOLDEN_SEED))

    assert once == twice


@pytest.mark.parametrize("twin", TWINS, ids=lambda path: path.stem)
def test_a_seed_changes_only_the_moss(twin: Path) -> None:
    one = placed(finalized(twin, GOLDEN_SEED))
    other = placed(finalized(twin, OTHER_SEED))

    assert one.keys() == other.keys()
    changed = {cell for cell in one if one[cell] != other[cell]}
    assert changed
    for cell in changed:
        assert {one[cell].name, other[cell].name} <= MOSS_FAMILY, f"{cell} changed with the seed"


def test_the_house_is_cottage_scale_with_two_storeys(fixture_grid: GridFactory) -> None:
    grid = fixture_grid(CLEAN.stem)
    bounds = grid.bounds()

    assert bounds is not None
    assert bounds.size == SIZE
    assert max(bounds.size) <= SIDE_LIMIT
    levels = detect_levels(grid).levels
    assert [level.floor_y for level in levels] == [GROUND, UPPER]
    assert [level.cut_y for level in levels] == [UPPER, ROOF_CUT]


def test_the_default_set_is_eight_views(fixture_grid: GridFactory) -> None:
    assert default_views(fixture_grid(CLEAN.stem)) == VIEWS


def test_the_stair_climbs_on_the_side_the_section_keeps(fixture_grid: GridFactory) -> None:
    grid = fixture_grid(CLEAN.stem)
    section = default_section(grid)

    assert section == Section(Axis.X, 9, Side.EAST)
    cut = BuildSpace.of(grid).world(Axis.X, section.coordinate)
    steps = [cell for cell, state in grid.blocks() if state.name == STAIR_NAME]
    assert steps
    assert all(cell.x < cut for cell in steps)


def test_the_stair_climbs_every_riser_to_the_loft(fixture_grid: GridFactory) -> None:
    """One tread per riser from the ground walking surface to the loft's, each one cell on from
    the last, so a climber walks up rather than jumping the last block."""
    treads = sorted(
        cell for cell, state in fixture_grid(CLEAN.stem).blocks() if state.name == STAIR_NAME
    )

    assert [cell.y for cell in treads] == list(range(GROUND + 1, UPPER + 1))
    assert len({cell.x for cell in treads}) == 1
    assert [cell.z for cell in treads] == [cell.y - GROUND + NORTH for cell in treads]


def test_the_house_furnishes_only_with_blocks_the_sheet_showed_drawing(
    fixture_grid: GridFactory,
) -> None:
    names = {state.name for _, state in fixture_grid(CLEAN.stem).blocks()}

    assert names <= tier_names()
    for name in names:
        assert not any(family in name for family in BROKEN_FAMILIES), name


def test_the_twins_share_one_box_and_one_default_set(fixture_grid: GridFactory) -> None:
    clean = fixture_grid(CLEAN.stem)
    defects = fixture_grid(DEFECTS.stem)

    assert clean.bounds() == defects.bounds()
    assert default_views(clean) == default_views(defects)
    assert storeys(clean) == storeys(defects)


def test_the_twins_differ_in_a_handful_of_cells_and_nothing_else(
    fixture_grid: GridFactory,
) -> None:
    clean = placed(fixture_grid(CLEAN.stem))
    defects = placed(fixture_grid(DEFECTS.stem))

    differing = {
        cell for cell in clean.keys() | defects.keys() if clean.get(cell) != defects.get(cell)
    }
    assert len(differing) == DEFECT_CELLS


def test_the_defect_twin_adds_no_material_the_house_lacks(fixture_grid: GridFactory) -> None:
    clean = {state.name for _, state in fixture_grid(CLEAN.stem).blocks()}
    defects = {state.name for _, state in fixture_grid(DEFECTS.stem).blocks()}

    assert defects <= clean


def test_the_house_module_is_not_a_blueprint(tmp_path: Path, fake_renderer: FakeRenderer) -> None:
    result = CliRunner().invoke(app, ["build", str(HOUSE), "--runs", str(tmp_path / "runs")])

    assert result.exit_code == 1
    assert "build" in result.output
    assert not (tmp_path / "runs").exists()


@pytest.mark.render
def test_the_clean_twin_renders_its_default_set_with_nothing_undrawable(
    renderer: Path, tmp_path: Path
) -> None:
    result = build_run(CLEAN, runs_root=tmp_path / "runs", seed=GOLDEN_SEED)

    assert tuple(path.stem for path in result.renders) == VIEWS
    for name, record in result.views.views.items():
        picture = result.iteration.path / record.file
        assert picture.is_file(), f"{name} wrote no file"
        assert picture.read_bytes()[:8] == PNG_SIGNATURE
        assert max(record.pixels) <= IMAGE_SIDE, f"{name} is {record.pixels}"
        assert record.bytes < IMAGE_BUDGET_BYTES, f"{name} is {record.bytes} bytes"
    assert result.views.unrendered == ()
    assert result.views.retries == ()
    assert result.views.wall_ms is not None
    assert 0 < result.views.wall_ms < TARGET_MS * 3, (
        f"the default set took {result.views.wall_ms} ms against D15's {TARGET_MS} ms target"
    )
