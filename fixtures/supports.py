"""The support probe: one decor block per row, the thing under or over it, and where it stands.

`api/interior.py` decides what holds a block up from a hand-set table (DP18), and a hand-set
table is a guess until the game has been asked. This is the matrix the paste lane asks with, kept
as data beside the grid that lays it out so a row can be added without touching the session or
the test.

Every row owns its own column of the grid, `SPACING` apart on x, so no row's support, decor or
nudge ever touches another's and one wrong answer cannot cascade. The decor always sits at
`DECOR_Y`; a `BELOW` row puts its support one course under it and an `ABOVE` row one course over
it. A row with no support is a negative control: the game must strip its decor, and if it does
not then the probe has no teeth and proves nothing about the rows that passed.

The nudge cell is the cell each decor block is held by, which `PasteSession.settle` fills and
sets straight back. That cell and not one off to the side: a block is asked whether it can
survive when what holds it changes, and a poke at its north face is one it never hears. For a
control row the cell is air, so the nudge sets it to a block and back to air and the decor is
asked the question with nothing under it.
"""

from dataclasses import dataclass
from typing import Final

from baumeister.block import BlockState
from baumeister.grid import Cell, Grid

BELOW: Final = "below"
ABOVE: Final = "above"

SPACING: Final = 2
"""Columns between one row and the next: one gap cell, so nothing is ever six-adjacent."""

DECOR_Y: Final = 1


@dataclass(frozen=True)
class Row:
    """One question for the game: does a `decor` block survive with `support` on its `side`."""

    decor: str
    support: str | None
    """None is the negative control: nothing on that side at all."""

    side: str

    @property
    def step(self) -> int:
        """Which way the support sits from the decor: down for BELOW, up for ABOVE."""
        return -1 if self.side == BELOW else 1

    @property
    def name(self) -> str:
        """A test id a person can read in a failure line."""
        return f"{self.decor} {self.side} {self.support or 'nothing'}"


ROWS: Final[tuple[Row, ...]] = (
    Row("lantern", "stone", BELOW),
    Row("lantern", "oak_slab[type=top]", BELOW),
    Row("lantern", "oak_stairs[half=top]", BELOW),
    Row("lantern", "spruce_fence", BELOW),
    Row("lantern", "cobblestone_wall", BELOW),
    Row("lantern", "oak_fence_gate", BELOW),
    Row("lantern", "dirt_path", BELOW),
    Row("lantern", "oak_slab[type=bottom]", BELOW),
    Row("lantern", None, BELOW),
    Row("lantern[hanging=true]", "stone", ABOVE),
    Row("lantern[hanging=true]", "spruce_fence", ABOVE),
    Row("lantern[hanging=true]", "cobblestone_wall", ABOVE),
    Row("lantern[hanging=true]", "oak_slab[type=bottom]", ABOVE),
    Row("lantern[hanging=true]", "oak_stairs[half=bottom]", ABOVE),
    Row("lantern[hanging=true]", "iron_bars", ABOVE),
    Row("lantern[hanging=true]", "oak_fence_gate", ABOVE),
    Row("lantern[hanging=true]", None, ABOVE),
    Row("torch", "stone", BELOW),
    Row("torch", "spruce_fence", BELOW),
    Row("torch", "dirt_path", BELOW),
    Row("moss_carpet", "stone", BELOW),
    Row("moss_carpet", "dirt_path", BELOW),
    Row("flower_pot", "stone", BELOW),
    Row("flower_pot", "spruce_fence", BELOW),
)
"""The matrix. The two rows with no support are the negative controls and are read first."""

CONTROLS: Final = tuple(row for row in ROWS if row.support is None)


def column(index: int) -> int:
    """Where a row stands on x, in the grid's own frame."""
    return index * SPACING


def probe_grid() -> Grid:
    """Every row laid out, the decor and whatever holds it, and nothing else."""
    grid = Grid()
    for index, row in enumerate(ROWS):
        x = column(index)
        grid.set_block(x, DECOR_Y, 0, BlockState.parse(row.decor))
        if row.support is not None:
            grid.set_block(x, DECOR_Y + row.step, 0, BlockState.parse(row.support))
    return grid


def nudges() -> frozenset[Cell]:
    """The cell that holds each row's decor, in the grid's own frame: what `settle` pokes."""
    return frozenset(Cell(column(index), DECOR_Y + row.step, 0) for index, row in enumerate(ROWS))


def decor_cells(grid: Grid) -> tuple[Cell, ...]:
    """Where each row's decor sits in the frame a readback is keyed in: one per row, in order."""
    bounds = grid.bounds()
    if bounds is None:
        raise ValueError("the probe grid is empty, so no row has a cell to read back")
    return tuple(
        Cell(column(index) - bounds.min.x, DECOR_Y - bounds.min.y, -bounds.min.z)
        for index in range(len(ROWS))
    )
