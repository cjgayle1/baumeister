"""The gate cottage, linted: the frozen artifact the P3 gate was scored on, held where a change
to the vocabulary will meet it.

`fixtures/cottage.py` is the building the owner judged, and the rework that follows the gate must
not move it. The three numbers the gate reported are the three assertions here: 1800 placed cells,
nine of nine checks clean, and nothing placed by hand. Nothing names a cell, for the reason
`tests/test_lint_cottage_early.py` names none: the rooms, the faces and the raw frame are all
derived, so a coordinate written down here would rot the first time the fixture moved a wall.

The byte checksum of the schematic is not asserted here. This lane builds the grid and never
writes one, so that check belongs to the CLI, where a build at the golden seed is compared against
the recorded md5.
"""

from collections.abc import Callable

from baumeister.grid import Grid
from baumeister.lint import carve_share, lint_build, raw_share

GridFactory = Callable[[str], Grid]

COTTAGE = "cottage"
PLACED = 1800
CHECKS = 9


def test_the_cottage_is_the_size_the_gate_measured(fixture_grid: GridFactory) -> None:
    assert len(fixture_grid(COTTAGE)) == PLACED


def test_every_one_of_the_nine_checks_still_finds_nothing(fixture_grid: GridFactory) -> None:
    report = lint_build(fixture_grid(COTTAGE))

    assert report.clean == CHECKS
    assert report.findings == 0


def test_nothing_in_the_cottage_was_placed_by_hand(fixture_grid: GridFactory) -> None:
    grid = fixture_grid(COTTAGE)

    share = raw_share(grid.events, grid)

    assert (share.cells, share.raw, share.stray) == (PLACED, 0, 0)
    assert share.share == 0.0


def test_the_authors_three_carves_are_the_whole_carve_share(fixture_grid: GridFactory) -> None:
    """The D6 number beside the raw share. The 16 counted cells are the author's three
    `box(..., "air")` calls, lines 131, 132 and 255 of `fixtures/cottage.py`, the workaround the
    raw share cannot see. The 40 cut cells are `stairwell`, `hearth`, `chimney` and `dormer`
    emptying what their documented job empties: seen, not counted."""
    grid = fixture_grid(COTTAGE)

    share = carve_share(grid.events)

    assert (share.cells, share.carved, share.cut) == (PLACED, 16, 40)
    assert share.by_verb == (("box", 16),)
