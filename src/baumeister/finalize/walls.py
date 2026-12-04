from typing import Final

from baumeister.block import BlockState
from baumeister.finalize.facts import Kind, StateFacts
from baumeister.finalize.fences import gate_faces_across
from baumeister.finalize.sides import Side
from baumeister.finalize.view import Neighbourhood, above, beside, flag
from baumeister.grid import Cell

NONE: Final = "none"
LOW: Final = "low"
TALL: Final = "tall"


def wall_state(view: Neighbourhood, cell: Cell, state: BlockState) -> BlockState:
    """Sides and post from `WallBlock.connectsTo`, `updateShape`, `makeWallState` and
    `shouldRaisePost`, reading the finalized block above."""
    top = view.state(above(cell))
    top_facts = view.facts.of(top)
    sides = {side: _side(view, cell, side, top_facts) for side in Side}
    post = _raises_post(sides, top, view.kinds_of(top), top_facts)
    return state.with_properties(
        **{side.value: value for side, value in sides.items()}, up=flag(post)
    )


def _side(view: Neighbourhood, cell: Cell, side: Side, top: StateFacts) -> str:
    if not _connects(view, cell, side):
        return NONE
    return TALL if side in top.covers_side else LOW


def _connects(view: Neighbourhood, cell: Cell, side: Side) -> bool:
    neighbour = beside(cell, side)
    kinds = view.kinds(neighbour)
    facing = side.opposite
    if Kind.WALL in kinds or Kind.BARS in kinds:
        return True
    if Kind.CONNECTION_EXCEPTION not in kinds and facing in view.facts_at(neighbour).sturdy:
        return True
    return Kind.FENCE_GATE in kinds and gate_faces_across(view.state(neighbour), facing)


def _raises_post(
    sides: dict[Side, str], top: BlockState, kinds: frozenset[Kind], top_facts: StateFacts
) -> bool:
    if Kind.WALL in kinds and top.get("up") == "true":
        return True
    none = {side: value == NONE for side, value in sides.items()}
    if all(none.values()) or none[Side.NORTH] != none[Side.SOUTH]:
        return True
    if none[Side.EAST] != none[Side.WEST]:
        return True
    high = (sides[Side.NORTH] == TALL and sides[Side.SOUTH] == TALL) or (
        sides[Side.EAST] == TALL and sides[Side.WEST] == TALL
    )
    if high:
        return False
    return Kind.WALL_POST_OVERRIDE in kinds or top_facts.covers_post
