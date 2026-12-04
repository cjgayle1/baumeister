from baumeister.block import BlockState
from baumeister.finalize.facts import Kind
from baumeister.finalize.sides import Side
from baumeister.finalize.view import Neighbourhood, beside, flag
from baumeister.grid import Cell


def fence_state(view: Neighbourhood, cell: Cell, state: BlockState) -> BlockState:
    """Every side from `FenceBlock.connectsTo`, `isSameFence` and
    `FenceGateBlock.connectsToDirection`."""
    wooden = Kind.WOODEN_FENCE in view.kinds_of(state)
    return state.with_properties(
        **{side.value: flag(_connects(view, cell, side, wooden)) for side in Side}
    )


def _connects(view: Neighbourhood, cell: Cell, side: Side, wooden: bool) -> bool:
    neighbour = beside(cell, side)
    kinds = view.kinds(neighbour)
    facing = side.opposite
    if Kind.CONNECTION_EXCEPTION not in kinds and facing in view.facts_at(neighbour).sturdy:
        return True
    if Kind.FENCE in kinds and (Kind.WOODEN_FENCE in kinds) == wooden:
        return True
    return Kind.FENCE_GATE in kinds and gate_faces_across(view.state(neighbour), facing)


def gate_faces_across(gate: BlockState, facing: Side) -> bool:
    """`FenceGateBlock.connectsToDirection`: the gate's facing lies on the axis a quarter turn
    from the direction the connection comes from."""
    return Side(gate.get("facing")).axis == facing.clockwise.axis
