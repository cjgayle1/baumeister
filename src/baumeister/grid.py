"""The sparse world a blueprint writes into, and the log of how it got that way.

A `Grid` is two things at once: a map of coordinates to block states, and the ordered list of
writes that produced it (D4). The map is what the schematic writer reads and what the finalizer
rewrites; the log is history and is never rewritten, so an overwritten cell still remembers what
stood there first.

Air is absence. A cell nobody wrote and a cell explicitly set to `minecraft:air` are the same
cell, so `get_block` is total and a blueprint never threads a `None` check through a read. Only
that exact name clears a cell: `cave_air` and `void_air` are ordinary blocks and are stored like
any other.

Cells come out in ascending y, then z, then x. That is Sponge v3's block-array index order, so
the writer walks `blocks()` straight through, and it is bottom-up, which is what live mode needs
so that a gravity block lands on something.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Final, NamedTuple

from baumeister.block import BlockState
from baumeister.errors import BaumeisterError
from baumeister.events import PlacementEvent

AIR: Final = BlockState("air")


class MissingCell(BaumeisterError):
    """A write that may only change a placed cell named one that is not placed."""


class Cell(NamedTuple):
    """One position, as a named `(x, y, z)` triple of whole numbers.

    A plain tuple everywhere a tuple works, so `cell.x` and `x, y, z = cell` both read, and a
    call that takes an `(x, y, z)` takes one of these without being told about it.
    """

    x: int
    y: int
    z: int


@dataclass(frozen=True)
class Bounds:
    """Inclusive corners of the placed cells."""

    min: Cell
    max: Cell

    @property
    def size(self) -> tuple[int, int, int]:
        """Width (x), height (y), length (z), inclusive: Sponge v3's three size fields."""
        return (
            self.max.x - self.min.x + 1,
            self.max.y - self.min.y + 1,
            self.max.z - self.min.z + 1,
        )

    @property
    def volume(self) -> int:
        width, height, length = self.size
        return width * height * length


class Grid:
    """A sparse map of cells to block states, plus the ordered log of every write (D4).

    Air is absence: setting a cell to `minecraft:air` removes it and still records an event.
    """

    def __init__(self) -> None:
        self._cells: dict[Cell, BlockState] = {}
        self._events: list[PlacementEvent] = []

    def set_block(
        self, x: int, y: int, z: int, state: BlockState, label: str | None = None
    ) -> None:
        """The blueprint verb (D6).

        Always appends a placement event, including on an overwrite and including a write of
        air, because the log is history and history includes the writes that undid something.
        """
        self._events.append(PlacementEvent(x=x, y=y, z=z, state=state, label=label))
        cell = Cell(x, y, z)
        if state.name == AIR.name:
            self._cells.pop(cell, None)
            return
        self._cells[cell] = state

    def get_block(self, x: int, y: int, z: int) -> BlockState:
        """AIR for a cell nobody placed; never None. Occupancy is asked with `in`."""
        return self._cells.get(Cell(x, y, z), AIR)

    def fill(
        self,
        x1: int,
        y1: int,
        z1: int,
        x2: int,
        y2: int,
        z2: int,
        state: BlockState,
        label: str | None = None,
    ) -> None:
        """The inclusive box, corners in any order (D6).

        Writes in y, then z, then x, so the event log is bottom-up and matches `blocks()`.
        """
        low_x, high_x = _ordered(x1, x2)
        low_y, high_y = _ordered(y1, y2)
        low_z, high_z = _ordered(z1, z2)
        for y in range(low_y, high_y + 1):
            for z in range(low_z, high_z + 1):
                for x in range(low_x, high_x + 1):
                    self.set_block(x, y, z, state, label)

    def set_finalized(self, x: int, y: int, z: int, state: BlockState) -> None:
        """The finalizer's write (step 7): replaces the state of a placed cell, records nothing.

        Events are never rewritten (D4), so the finalizer needs a door that does not log. It
        recomputes and never invents, so a cell that is not placed is an error rather than a
        new block.
        """
        cell = Cell(x, y, z)
        if cell not in self._cells:
            raise MissingCell(
                f"nothing is placed at ({x}, {y}, {z}), so there is no state to finalize there; "
                f"the finalizer recomputes placed cells and never places new ones"
            )
        self._cells[cell] = state

    def bounds(self) -> Bounds | None:
        """The inclusive corners of everything placed, or None while nothing is."""
        if not self._cells:
            return None
        xs = [cell.x for cell in self._cells]
        ys = [cell.y for cell in self._cells]
        zs = [cell.z for cell in self._cells]
        return Bounds(
            min=Cell(min(xs), min(ys), min(zs)),
            max=Cell(max(xs), max(ys), max(zs)),
        )

    def blocks(self) -> Iterator[tuple[Cell, BlockState]]:
        """Ascending y, then z, then x: Sponge v3's block-array index order."""
        for cell in sorted(self._cells, key=_index_order):
            yield cell, self._cells[cell]

    @property
    def events(self) -> tuple[PlacementEvent, ...]:
        """The writes so far, in order. A tuple, so nothing outside can edit the history."""
        return tuple(self._events)

    def __len__(self) -> int:
        return len(self._cells)

    def __contains__(self, cell: tuple[int, int, int]) -> bool:
        return Cell(*cell) in self._cells


def _ordered(first: int, second: int) -> tuple[int, int]:
    return (first, second) if first <= second else (second, first)


def _index_order(cell: Cell) -> tuple[int, int, int]:
    return (cell.y, cell.z, cell.x)
