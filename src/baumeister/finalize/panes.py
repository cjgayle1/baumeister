from baumeister.block import BlockState
from baumeister.finalize.facts import Kind
from baumeister.finalize.sides import Side
from baumeister.finalize.view import Neighbourhood, beside, flag
from baumeister.grid import Cell


def pane_state(view: Neighbourhood, cell: Cell, state: BlockState) -> BlockState:
    """Every side from `IronBarsBlock.attachsTo`: sturdy faces minus the exceptions, any bars or
    pane, any wall. Fence gates do not count."""
    return state.with_properties(**{side.value: flag(_attaches(view, cell, side)) for side in Side})


def _attaches(view: Neighbourhood, cell: Cell, side: Side) -> bool:
    neighbour = beside(cell, side)
    kinds = view.kinds(neighbour)
    if Kind.BARS in kinds or Kind.WALL in kinds:
        return True
    return (
        Kind.CONNECTION_EXCEPTION not in kinds and side.opposite in view.facts_at(neighbour).sturdy
    )
