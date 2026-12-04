"""The read side of the finalizer: what a rule may know about the cells around it."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from baumeister.block import BlockState
from baumeister.finalize.facts import Kind, ShapeFacts, StateFacts
from baumeister.finalize.sides import Side
from baumeister.grid import AIR, Cell
from baumeister.registry import Registry

TRUE: Final = "true"
FALSE: Final = "false"


def beside(cell: Cell, side: Side, dy: int = 0) -> Cell:
    return Cell(cell.x + side.dx, cell.y + dy, cell.z + side.dz)


def above(cell: Cell) -> Cell:
    return Cell(cell.x, cell.y + 1, cell.z)


def below(cell: Cell) -> Cell:
    return Cell(cell.x, cell.y - 1, cell.z)


def flag(value: bool) -> str:
    return TRUE if value else FALSE


@dataclass(frozen=True)
class Neighbourhood:
    """The working states, every one complete; a cell outside the build is air (P6)."""

    working: Mapping[Cell, BlockState]
    registry: Registry
    facts: ShapeFacts

    def state(self, cell: Cell) -> BlockState:
        return self.working.get(cell, AIR)

    def facts_at(self, cell: Cell) -> StateFacts:
        return self.facts.of(self.state(cell))

    def kinds(self, cell: Cell) -> frozenset[Kind]:
        return self.facts.kinds(self.state(cell).name)

    def kinds_of(self, state: BlockState) -> frozenset[Kind]:
        return self.facts.kinds(state.name)
