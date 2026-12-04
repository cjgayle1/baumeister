"""The coverage sheet holds the whole vocabulary, one block to a cell, and fits the budget.

Properties, never coordinates, so the layout can be rearranged without this module changing. What
the sheet has to be true of is that every tier name is on it exactly once, that nothing but the
pedestals and the backing blocks touches anything (a fence that touches a fence is a different
shape and the sheet stops being one block per cell), and that the pictures come out readable.

The render-marked test at the bottom is where the tier file's render annotation is proved. It
asserts the contents of both lists, because since P3 step 9 the contents are the claim: `untextured`
is empty, every sprite a drawn block asks for is either in the atlas or deliberately blank, and
`unrendered` is exactly the set `tiers.toml` annotates. The annotation is a hand-written fact about
the drop and this is the only place the drop answers back, so a drop bump that gives a banner a
model reads here as "re-cut the annotation" rather than as a mystery in a picture.
"""

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

import pytest

from baumeister.block import BlockState
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.palette import LISTED, default_tiers
from baumeister.registry import ShapeFamily, default_registry
from baumeister.render import IMAGE_BUDGET_BYTES, IMAGE_SIDE, ImageBudget, render_views
from baumeister.views import default_views
from fixtures.coverage import GROUND, subjects

GridFactory = Callable[[str], Grid]

SHEET: Final = Path(__file__).resolve().parent.parent / "fixtures" / "coverage.py"
NAME: Final = "coverage"
GROUND_NAME: Final = BlockState(name=GROUND).name
SIDES: Final = ((1, 0), (-1, 0), (0, 1), (0, -1))
CONNECTING: Final = (ShapeFamily.FENCE, ShapeFamily.PANE, ShapeFamily.WALL)
ISO_VIEWS: Final = ("iso_045", "iso_135", "iso_225", "iso_315")
TOP_VIEW: Final = "top"
SECTION_PREFIX: Final = "sec_"
CUTAWAY_PREFIX: Final = "cut_"

READABLE_PIXELS: Final = 16
"""A vanilla block texture's own resolution, and the bar the sheet has to clear to be worth
looking at.

Measured on this drop: 238 subjects at 16 columns give bounds 46 x 3 x 43 and 514 blocks, which
`ImageBudget.of` turns into 22 pixels a block. The tiers have to roughly double before the sheet
falls to the eight-pixel floor.
"""


def tier_names() -> frozenset[str]:
    tiers = default_tiers()
    return frozenset(name for tier in LISTED for name in tiers.names(tier))


def placed(grid: Grid) -> Mapping[Cell, BlockState]:
    return dict(grid.blocks())


def test_every_name_the_tiers_hold_is_a_subject_exactly_once() -> None:
    listed = subjects()

    assert len(listed) == len(set(listed))
    assert frozenset(listed) == tier_names()


def test_the_sheets_materials_are_exactly_the_names_the_tiers_hold(
    fixture_grid: GridFactory,
) -> None:
    """The proof that the tiers are read rather than copied.

    The pedestals and the backing blocks are GROUND, which is itself a core tier name, so the
    sheet's material count is the vocabulary's own count and nothing else.
    """
    drawn = {state.name for _, state in fixture_grid(NAME).blocks()}

    assert drawn == tier_names()
    assert GROUND_NAME in tier_names()


def test_nothing_but_the_pedestals_and_the_backings_touches_anything(
    fixture_grid: GridFactory,
) -> None:
    cells = placed(fixture_grid(NAME))

    for cell, state in cells.items():
        if state.name == GROUND_NAME:
            continue
        for dx, dz in SIDES:
            neighbour = cells.get(Cell(cell.x + dx, cell.y, cell.z + dz))
            assert neighbour is None or neighbour.name == GROUND_NAME, (
                f"{state.name} at {tuple(cell)} touches {neighbour}, so the two read as one shape"
            )


def test_no_connecting_block_finalizes_connected_and_no_stair_bends(
    fixture_grid: GridFactory,
) -> None:
    registry = default_registry()

    for cell, state in placed(fixture_grid(NAME)).items():
        family = registry.family(state.name)
        if family in CONNECTING:
            joined = {state.get(side) for side in ("north", "south", "east", "west")}
            assert joined <= {"false", "none"}, f"{state} at {tuple(cell)} connected to something"
        if family is ShapeFamily.STAIRS:
            assert state.get("shape") == "straight", f"{state} at {tuple(cell)} bent"


def test_every_door_has_its_upper_half(fixture_grid: GridFactory) -> None:
    """`finalize` raises DoorHalfMissing for a lone lower half, so the sheet would not build
    otherwise. Stated here because a reader of the fixture will wonder why doors are the one
    family written as two blocks."""
    registry = default_registry()
    cells = placed(fixture_grid(NAME))
    lowers = [
        (cell, state)
        for cell, state in cells.items()
        if registry.family(state.name) is ShapeFamily.DOOR and state.get("half") == "lower"
    ]

    assert lowers
    for cell, state in lowers:
        upper = cells.get(Cell(cell.x, cell.y + 1, cell.z))
        assert upper is not None
        assert upper.name == state.name
        assert upper.get("half") == "upper"


def test_the_sheet_is_drawn_big_enough_to_read(fixture_grid: GridFactory) -> None:
    bounds = fixture_grid(NAME).bounds()

    assert bounds is not None
    assert ImageBudget.of(bounds.size).pixels_per_block >= READABLE_PIXELS


def test_a_flat_sheet_has_no_storey_so_the_default_set_has_no_cutaway(
    fixture_grid: GridFactory,
) -> None:
    names = default_views(fixture_grid(NAME))

    assert names[: len(ISO_VIEWS)] == ISO_VIEWS
    assert TOP_VIEW in names
    assert not [name for name in names if name.startswith(CUTAWAY_PREFIX)]
    assert len([name for name in names if name.startswith(SECTION_PREFIX)]) == 1


def test_the_sheet_is_the_same_at_every_seed() -> None:
    blueprint = load_blueprint(SHEET)

    once = placed(finalize(run_blueprint(blueprint, 1)))
    twice = placed(finalize(run_blueprint(blueprint, 9999)))

    assert once == twice


@pytest.mark.render
def test_the_sheet_renders_inside_the_budget_and_names_what_it_could_not_draw(
    renderer: Path, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid(NAME)

    _, result = render_views(grid, default_views(grid), tmp_path, source="fixtures/coverage.py")

    for view in result.views:
        assert view.downscales == 0, f"{view.name} was halved to fit, so the sheet is unreadable"
        assert max(view.pixels) <= IMAGE_SIDE, f"{view.name} is {view.pixels}"
        assert view.bytes < IMAGE_BUDGET_BYTES, f"{view.name} is {view.bytes} bytes"
    drew = frozenset(result.unrendered)
    annotated = default_tiers().unrendered
    assert drew == annotated, (
        f"the renderer draws no model for {sorted(drew - annotated)} and the annotation does not "
        f"say so, and says so for {sorted(annotated - drew)} which now draws; re-cut "
        f"[render] unrendered in src/baumeister/data/palettes/tiers.toml"
    )
    assert drew <= tier_names()
    assert sum(view.placeholders for view in result.views) > 0

    assert not result.untextured, (
        "every sprite a drawn block asks for is in the atlas or is deliberately blank, so a name "
        f"here is a real gap: {[(row.name, row.textures) for row in result.untextured]}"
    )
