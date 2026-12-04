"""The style swatch draws the style file and nothing else, and lints clean of off-palette cells.

Properties, never coordinates, so the sheet can be re-laid without this module changing. What the
swatch has to be true of is that every block on it came from the style file or from the two
opening blocks the fixture names, that nothing on it is on the file's never-list, that every
part's primary is on the picture, that the two roofs stand apart as two subjects, and that the
same seed draws the same grid. Whether the roofs read as planes separate from the walls is the
owner's call on the renders, and no test here claims it.
"""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

from baumeister.api.materials import Role
from baumeister.block import BlockState
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.lint import CheckName, lint_build
from baumeister.style import Part, default_style
from fixtures.swatch import OPENINGS

GridFactory = Callable[[str], Grid]

SWATCH: Final = Path(__file__).resolve().parent.parent / "fixtures" / "swatch.py"
NAME: Final = "swatch"
STONE: Final = "stone"
OPENING_NAMES: Final = frozenset(BlockState(name=name).name for name in OPENINGS)


def placed(grid: Grid) -> Mapping[Cell, BlockState]:
    return dict(grid.blocks())


def drawn(grid: Grid) -> frozenset[str]:
    return frozenset(state.name for _, state in grid.blocks())


def test_everything_drawn_comes_from_the_style_file_or_the_two_openings(
    fixture_grid: GridFactory,
) -> None:
    style = default_style()
    names = drawn(fixture_grid(NAME))

    assert names <= style.blocks() | OPENING_NAMES
    assert not names & style.never


def test_the_swatch_has_no_off_palette_cell(fixture_grid: GridFactory) -> None:
    report = lint_build(fixture_grid(NAME))

    assert report.check(CheckName.OFF_PALETTE_BLOCKS).count == 0


def test_every_part_puts_its_primary_on_the_picture(fixture_grid: GridFactory) -> None:
    style = default_style()
    names = drawn(fixture_grid(NAME))

    for part in Part:
        primary = {state.name for state in style.materials(part).blocks(Role.PRIMARY)}
        assert primary & names, f"nothing of the {part} part's primary is drawn"


def test_the_two_roofs_stand_apart_west_and_east(fixture_grid: GridFactory) -> None:
    style = default_style()
    cells = placed(fixture_grid(NAME))
    timber = style.materials(Part.ROOF).blocks()[0].name
    stone = style.materials(Part.ROOF, alternate=STONE).blocks()[0].name
    timber_x = {cell.x for cell, state in cells.items() if state.name == timber}
    stone_x = {cell.x for cell, state in cells.items() if state.name == stone}

    assert timber_x and stone_x
    assert max(timber_x) < min(stone_x)


def test_the_same_seed_draws_the_same_swatch() -> None:
    blueprint = load_blueprint(SWATCH)

    once = placed(finalize(run_blueprint(blueprint, 1)))
    twice = placed(finalize(run_blueprint(blueprint, 1)))

    assert once == twice
