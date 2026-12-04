"""What holds a block up, asked of the real 26.2 server (ADR-022).

`api/interior.py`'s support rule is a hand-set table (DP18), and a hand-set table is a guess until
the game has been asked. This is the asking: `fixtures/supports.py`'s matrix laid out one row per
column, set through vanilla `/setblock`, every decor cell nudged so the game is made to judge it
again, and the world read back.

What is claimed is soundness and not equality: **everything `place` accepts, the game keeps**. The
other direction is deliberately not asserted. Vanilla keeps a `/setblock` bed floating in mid-air,
and a `place` that allowed one would be worse and not better, so `place` is allowed to be stricter
than the game and is only forbidden from being looser.

The controls are read first and on their own. A lantern with nothing under it and one with nothing
over it must both come back air; if they do not, the nudge did nothing, every other row passed for
free, and the probe proved nothing at all. Nothing here skips: a skipped paste lane is not a pass,
so a row `place` refuses is left out of the soundness list rather than skipped out of the run, and
a separate test says the matrix still holds rows of both kinds.

One corner of its own, far from every corner in `tests/test_paste.py`, so no leftover from another
case can sit beside a row.
"""

import random
from typing import Final

import pytest

from baumeister.api.interior import NoSupport, place
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from baumeister.schematic import Schematic
from fixtures.paste import GROUND_Y, PasteSession
from fixtures.supports import DECOR_Y, ROWS, Row, decor_cells, nudges, probe_grid

pytestmark = pytest.mark.paste

CORNER: Final = Cell(2000, GROUND_Y, 1100)
NAME: Final = "support-probe"
CELLS: Final = decor_cells(probe_grid())

NAMED_PAIRS: Final = (
    Row("lantern", "spruce_fence", "below"),
    Row("lantern[hanging=true]", "spruce_fence", "above"),
)
"""The two the early cottage lost both its garden lamps to."""


@pytest.fixture(scope="module")
def probe(paste_session: PasteSession) -> Schematic:
    """The whole matrix settled once. Every test in this file reads the same world."""
    return paste_session.settle(probe_grid(), CORNER, NAME, nudges())


def kept(probe: Schematic, index: int) -> str | None:
    """The bare name the server kept in one row's decor cell, or None for air."""
    state = probe.blocks.get(CELLS[index])
    return None if state is None else bare(state.name)


def bare(name: str) -> str:
    """A name without its namespace and without the properties a row wrote."""
    return name.rpartition(":")[2].partition("[")[0]


def accepts(row: Row) -> bool:
    """Whether `place` would write this row, asked against a scratch grid holding its support."""
    grid = Grid()
    b = BuildContext(grid, random.Random(0), default_registry())
    if row.support is not None:
        b.set_block(0, DECOR_Y + row.step, 0, row.support)
    try:
        place(b, (0, DECOR_Y, 0), row.decor)
    except NoSupport:
        return False
    return True


def test_the_controls_have_teeth(probe: Schematic) -> None:
    """Read first and alone: a row with nothing to hold it must come back air, or the nudge did
    nothing and nothing else in this file means anything."""
    survived = [
        row.name
        for index, row in enumerate(ROWS)
        if row.support is None and kept(probe, index) is not None
    ]

    assert survived == []


def test_everything_place_accepts_the_game_keeps(probe: Schematic) -> None:
    """Soundness. A row `place` refuses is not asserted about: the game is allowed to be more
    permissive than we are, and for a bed in mid-air it is."""
    looser = [
        row.name
        for index, row in enumerate(ROWS)
        if accepts(row) and kept(probe, index) != bare(row.decor)
    ]

    assert looser == []


def test_the_matrix_asks_both_questions() -> None:
    """The guard on the test above: a matrix `place` refused every row of would pass it for
    nothing, and so would one the rule accepted every row of."""
    answers = {accepts(row) for row in ROWS}

    assert answers == {True, False}


@pytest.mark.parametrize("pair", NAMED_PAIRS, ids=[pair.name for pair in NAMED_PAIRS])
def test_a_garden_lamp_goes_down_on_a_fence_post_both_ways_up(probe: Schematic, pair: Row) -> None:
    """The two named pairs, found by value rather than by index, so a reordered matrix cannot
    quietly stop testing them."""
    index = ROWS.index(pair)

    assert accepts(pair)
    assert kept(probe, index) == bare(pair.decor)


def test_a_lantern_hung_under_a_fence_gate_is_stripped(probe: Schematic) -> None:
    """The one refusal the widening was walked back for. `place` refuses the row, so the
    soundness test above passes over it without asking; this pins the game's answer the refusal
    was bought with, so a future widening cannot quietly reopen it."""
    index = ROWS.index(Row("lantern[hanging=true]", "oak_fence_gate", "above"))

    assert not accepts(Row("lantern[hanging=true]", "oak_fence_gate", "above"))
    assert kept(probe, index) is None
