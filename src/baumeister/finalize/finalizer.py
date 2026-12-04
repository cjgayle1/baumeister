"""The pass: one grid in, a new grid out with every finalizer-owned state recomputed (D7).

Vanilla reaches its steady state by cascading shape updates: a cell that changes tells its
neighbours, and they look again. The pass does the same over the build (P4). Every rule-bearing
cell is evaluated once, top layer first, and a cell whose state changes puts every cell around it
back on the list, until the list is empty. The order is only an economy: a wall reads the
finalized block above it, so top-down settles a tall wall in one sweep.
"""

import heapq
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import Final

from baumeister.block import BlockState
from baumeister.finalize.doors import door_state
from baumeister.finalize.errors import FinalizeDidNotSettle
from baumeister.finalize.facts import ShapeFacts, default_facts
from baumeister.finalize.fences import fence_state
from baumeister.finalize.panes import pane_state
from baumeister.finalize.stairs import stair_state
from baumeister.finalize.view import Neighbourhood
from baumeister.finalize.walls import wall_state
from baumeister.grid import Cell, Grid
from baumeister.registry import Registry, ShapeFamily, default_registry

MAX_PASSES: Final = 16
SHOWN: Final = 5

Rule = Callable[[Neighbourhood, Cell, BlockState], BlockState]

RULES: Final[Mapping[ShapeFamily, Rule]] = MappingProxyType(
    {
        ShapeFamily.FENCE: fence_state,
        ShapeFamily.WALL: wall_state,
        ShapeFamily.PANE: pane_state,
        ShapeFamily.STAIRS: stair_state,
        ShapeFamily.DOOR: door_state,
    }
)

_AROUND: Final = tuple(
    (dx, dy, dz)
    for dx in (-1, 0, 1)
    for dy in (-1, 0, 1)
    for dz in (-1, 0, 1)
    if (dx, dy, dz) != (0, 0, 0)
)


def finalize(grid: Grid, registry: Registry | None = None, facts: ShapeFacts | None = None) -> Grid:
    """New grid: events replayed, every placed cell completed, owned states recomputed (D7).

    The input is never changed. The result's events equal the input's (D4); its cells are the
    input's cells, completed against the registry, with the owned properties of every fence,
    wall, pane, stair and door worked out from their neighbours as the game would.
    """
    registry = registry or default_registry()
    facts = facts or default_facts()
    working = {cell: registry.complete(state) for cell, state in grid.blocks()}
    rules = {
        cell: rule
        for cell, state in working.items()
        if (rule := RULES.get(registry.family(state.name))) is not None
    }
    _settle(Neighbourhood(working, registry, facts), working, rules)

    result = Grid()
    for event in grid.events:
        result.set_block(event.x, event.y, event.z, event.state, event.label)
    for cell, state in working.items():
        registry.validate(state)
        if result.get_block(*cell) != state:
            result.set_finalized(cell.x, cell.y, cell.z, state)
    return result


def _settle(
    view: Neighbourhood, working: dict[Cell, BlockState], rules: Mapping[Cell, Rule]
) -> None:
    queue = [_priority(cell) for cell in rules]
    heapq.heapify(queue)
    queued = set(rules)
    budget = MAX_PASSES * len(rules)
    while queue:
        cell = _cell(heapq.heappop(queue))
        queued.discard(cell)
        budget -= 1
        if budget < 0:
            still = ", ".join(str(tuple(c)) for c in sorted(queued | {cell})[:SHOWN])
            raise FinalizeDidNotSettle(
                f"the states of {len(queued) + 1} cells were still changing after {MAX_PASSES} "
                f"evaluations per cell, among them {still}; this is a finalizer bug, not a "
                f"blueprint mistake"
            )
        current = working[cell]
        updated = rules[cell](view, cell, current)
        if updated == current:
            continue
        working[cell] = updated
        for dx, dy, dz in _AROUND:
            near = Cell(cell.x + dx, cell.y + dy, cell.z + dz)
            if near in rules and near not in queued:
                queued.add(near)
                heapq.heappush(queue, _priority(near))


def _priority(cell: Cell) -> tuple[int, int, int]:
    return (-cell.y, cell.z, cell.x)


def _cell(priority: tuple[int, int, int]) -> Cell:
    return Cell(priority[2], -priority[0], priority[1])
