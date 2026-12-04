from typing import Final

from baumeister.block import BlockState
from baumeister.finalize.errors import DoorHalfMissing
from baumeister.finalize.facts import Kind
from baumeister.finalize.sides import Side
from baumeister.finalize.view import Neighbourhood, above, below, beside
from baumeister.grid import Cell

LOWER: Final = "lower"
UPPER: Final = "upper"
LEFT: Final = "left"
RIGHT: Final = "right"


def door_state(view: Neighbourhood, cell: Cell, state: BlockState) -> BlockState:
    """A lower half's hinge from `DoorBlock.getHinge`, keeping the written hinge where vanilla
    would read the click (DV3); an upper half copied from its lower half, as
    `DoorBlock.updateShape` does (DV2)."""
    if state.get("half") == UPPER:
        lower = view.state(below(cell))
        if lower.name != state.name or lower.get("half") != LOWER:
            raise _missing(state, cell, below(cell), LOWER)
        return lower.with_properties(half=UPPER)
    upper = view.state(above(cell))
    if upper.name != state.name or upper.get("half") != UPPER:
        raise _missing(state, cell, above(cell), UPPER)
    return state.with_properties(hinge=_hinge(view, cell, state))


def _hinge(view: Neighbourhood, cell: Cell, state: BlockState) -> str:
    facing = Side(state.get("facing"))
    left, right = facing.counter_clockwise, facing.clockwise
    balance = (
        -_full(view, beside(cell, left))
        - _full(view, beside(cell, left, 1))
        + _full(view, beside(cell, right))
        + _full(view, beside(cell, right, 1))
    )
    door_left = _lower_door(view, beside(cell, left))
    door_right = _lower_door(view, beside(cell, right))
    if (door_left and not door_right) or balance > 0:
        return RIGHT
    if (door_right and not door_left) or balance < 0:
        return LEFT
    return state.get("hinge") or LEFT


def _full(view: Neighbourhood, cell: Cell) -> int:
    return 1 if view.facts_at(cell).full_block else 0


def _lower_door(view: Neighbourhood, cell: Cell) -> bool:
    state = view.state(cell)
    return Kind.DOOR in view.kinds_of(state) and state.get("half") == LOWER


def _missing(state: BlockState, cell: Cell, partner: Cell, half: str) -> DoorHalfMissing:
    wanted = state.with_properties(half=half)
    return DoorHalfMissing(
        f"the {state.get('half')} half of {state.name} at {tuple(cell)} has no {half} half at "
        f"{tuple(partner)}; a door is two blocks, so place {wanted} there too"
    )
