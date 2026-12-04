from baumeister.block import BlockState
from baumeister.finalize.facts import Kind
from baumeister.finalize.sides import Side
from baumeister.finalize.view import Neighbourhood, beside
from baumeister.grid import Cell


def stair_state(view: Neighbourhood, cell: Cell, state: BlockState) -> BlockState:
    """The shape from `StairBlock.getStairsShape` and `canTakeShape`."""
    return state.with_properties(shape=_shape(view, cell, state))


def _shape(view: Neighbourhood, cell: Cell, state: BlockState) -> str:
    facing = Side(state.get("facing"))
    half = state.get("half")
    behind = _stair(view, beside(cell, facing), half)
    if (
        behind is not None
        and behind.axis != facing.axis
        and _can_take_shape(view, cell, behind.opposite, facing, half)
    ):
        return "outer_left" if behind == facing.counter_clockwise else "outer_right"
    front = _stair(view, beside(cell, facing.opposite), half)
    if (
        front is not None
        and front.axis != facing.axis
        and _can_take_shape(view, cell, front, facing, half)
    ):
        return "inner_left" if front == facing.counter_clockwise else "inner_right"
    return "straight"


def _stair(view: Neighbourhood, cell: Cell, half: str | None) -> Side | None:
    """The facing of a stair of the same half at `cell`, or None."""
    state = view.state(cell)
    if Kind.STAIRS not in view.kinds_of(state) or state.get("half") != half:
        return None
    return Side(state.get("facing"))


def _can_take_shape(
    view: Neighbourhood, cell: Cell, side: Side, facing: Side, half: str | None
) -> bool:
    return _stair(view, beside(cell, side), half) != facing
