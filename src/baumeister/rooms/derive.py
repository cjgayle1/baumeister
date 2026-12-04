"""Where the rooms are, found in the finalized grid and never taken on trust.

A room is the enclosed air of one course, read at the course above a floor; a storey is the
floor its rooms stand on; a room's volume is the prism over its footprint. Derived and never
declared (D5): a blueprint that calls a room a room and then knocks its wall out has a hole,
and the only thing that can tell the difference is the grid.

The fill is per course rather than over the whole volume, and that is the one decision the P2
gate house forces. A six-connected flood of the whole build's enclosed air runs up the gate
house's stairwell opening and merges the ground-floor hall with the upper-floor study, which
reports four rooms where a person sees five. D5 names that case by name: a stairwell and an open
mezzanine are floor openings, and only derived reachability tells them from a hole. Read course
by course the same build reports five, and "levels are the floors of rooms" (D17) becomes true
by construction rather than by a second rule, because a room is found at the course above its
own floor and the floors are exactly the courses rooms were found at.

Five tests turn a component of air into a room, and each rejects a real thing that is not one:
enclosed rejects the outdoors, big enough rejects a flue, floored rejects a roof cavity, roofed
rejects a courtyard, and not-seen-already rejects the same room read one course higher. The last
is what makes one bottom-up pass report each room once: a room claims the prism over its
footprint when it is found, so the course above it is mostly claimed. One leaked column, a
stairwell or a hole in a floor, moves a few cells and never a majority.

This package judges nothing. A room with no light is reported as having no light; calling that a
finding is step 8's.
"""

from __future__ import annotations

from collections import Counter, deque
from collections.abc import Callable
from typing import Final

from baumeister.grid import AIR, Bounds, Cell, Grid
from baumeister.palette import PaletteTiers, default_tiers
from baumeister.registry import Registry, ShapeFamily, default_registry
from baumeister.rooms.report import Room, RoomReport, Storey

ROOM_MIN_CELLS: Final = 4
"""The smallest enclosed air that is a room rather than a nook: a 2x2 patch.

`LEVEL_MIN_CELLS`'s doctrine, applied to air instead of floor. Hand-set as the first threshold
and marked as such: the corpus tables that would settle it are P6.
"""

MAJORITY: Final = 0.5
"""What "most of it" means for the three share tests. Hand-set, and marked as such."""

HALF: Final = "half"
LOWER: Final = "lower"
"""A door is two cells and its lower one is the door: counting both would count every door
twice."""

Column = tuple[int, int]
"""A world (x, z) pair. Build space is a subtraction away and is done at the edge."""


def derive_rooms(
    grid: Grid,
    registry: Registry | None = None,
    tiers: PaletteTiers | None = None,
) -> RoomReport:
    """Every room of a finalized grid, and the storeys they stand on (D5, D17).

    A course at a time, bottom-up. The air of each course splits into four-connected
    components; a component is a room when it is enclosed by the frame, big enough, floored,
    roofed, and not a room already found lower down. Returns an empty report for a build with
    no enclosed air and for an empty grid, which is what makes the level heuristic the
    fallback rather than a competitor.
    """
    frame = grid.bounds()
    if frame is None:
        return RoomReport(storeys=())
    table = registry if registry is not None else default_registry()
    lights = (tiers if tiers is not None else default_tiers()).lights()
    placed = _placed_courses(grid)
    claimed: set[Cell] = set()
    found: list[Room] = []
    for y in range(frame.min.y + 1, frame.max.y + 1):
        for component in _components(_air(grid, frame, y)):
            room = _room(grid, frame, placed, claimed, component, y, table, lights)
            if room is not None:
                found.append(room)
    return RoomReport(storeys=_storeys(found))


def _room(
    grid: Grid,
    frame: Bounds,
    placed: dict[Column, tuple[int, ...]],
    claimed: set[Cell],
    component: frozenset[Column],
    y: int,
    registry: Registry,
    lights: frozenset[str],
) -> Room | None:
    """One component of air, judged against the five tests and measured when it passes.

    The tests run in the order they are cheapest to fail, and each one's share is over the
    component's own columns, so a big room and a small one are held to the same bar.
    """
    if _touches_the_edge(component, frame):
        return None
    if len(component) < ROOM_MIN_CELLS:
        return None
    if _share(component, lambda column: Cell(column[0], y, column[1]) in claimed) > MAJORITY:
        return None
    if _share(component, lambda column: (column[0], y - 1, column[1]) in grid) <= MAJORITY:
        return None
    ceilings = {column: _first_above(placed, column, y) for column in component}
    if _share(component, lambda column: ceilings[column] is not None) <= MAJORITY:
        return None
    prism = _prism(component, ceilings, y, frame)
    claimed |= prism
    boundary = _boundary(grid, prism)
    votes = Counter(course for course in ceilings.values() if course is not None)
    return Room(
        floor_y=y - 1 - frame.min.y,
        plan_y=y - frame.min.y,
        ceiling_y=_commonest(votes) - frame.min.y,
        footprint=frozenset((x - frame.min.x, z - frame.min.z) for x, z in component),
        doors=frozenset(_build(cell, frame) for cell in boundary if _is_door(grid, registry, cell)),
        lights=frozenset(
            _build(cell, frame) for cell in prism | boundary if grid.get_block(*cell).name in lights
        ),
    )


def _storeys(rooms: list[Room]) -> tuple[Storey, ...]:
    """The rooms gathered onto the floors they stand on, bottom floor first.

    A storey's cut is the commonest ceiling of its rooms weighted by footprint, so a cutaway of
    a storey with a big hall and a small pantry is taken over the hall. Rooms sort within a
    storey by their lowest (row, column), which is `Grid.blocks()`'s reading order projected
    flat, so the numbering is total and stable at every seed.
    """
    floors: dict[int, list[Room]] = {}
    for room in rooms:
        floors.setdefault(room.floor_y, []).append(room)
    return tuple(
        Storey(
            floor_y=floor_y,
            plan_y=floor_y + 1,
            cut_y=_commonest(_weighted(standing)),
            rooms=tuple(sorted(standing, key=_reading_order)),
        )
        for floor_y, standing in sorted(floors.items())
    )


def _weighted(rooms: list[Room]) -> Counter[int]:
    votes: Counter[int] = Counter()
    for room in rooms:
        votes[room.ceiling_y] += room.cells
    return votes


def _reading_order(room: Room) -> tuple[int, int]:
    """A room's lowest (row, column): where `Grid.blocks()` would reach it first."""
    return min((row, column) for column, row in room.footprint)


def _air(grid: Grid, frame: Bounds, y: int) -> frozenset[Column]:
    """Every empty column of one course, inside the frame."""
    return frozenset(
        (x, z)
        for z in range(frame.min.z, frame.max.z + 1)
        for x in range(frame.min.x, frame.max.x + 1)
        if grid.get_block(x, y, z).name == AIR.name
    )


def _components(air: frozenset[Column]) -> list[frozenset[Column]]:
    """The four-connected components of one course's air, in reading order.

    Four rather than eight, for `views/floors.py`'s reason: a diagonal leak is not one a person
    can walk through.
    """
    seen: set[Column] = set()
    found: list[frozenset[Column]] = []
    for start in sorted(air, key=_flat_order):
        if start in seen:
            continue
        seen.add(start)
        queue = deque([start])
        component: set[Column] = {start}
        while queue:
            x, z = queue.popleft()
            for neighbour in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)):
                if neighbour in air and neighbour not in seen:
                    seen.add(neighbour)
                    component.add(neighbour)
                    queue.append(neighbour)
        found.append(frozenset(component))
    return found


def _flat_order(column: Column) -> tuple[int, int]:
    return (column[1], column[0])


def _touches_the_edge(component: frozenset[Column], frame: Bounds) -> bool:
    """Whether any of it lies on the frame's rim, which is where the outdoors starts."""
    return any(
        x in (frame.min.x, frame.max.x) or z in (frame.min.z, frame.max.z) for x, z in component
    )


def _share(component: frozenset[Column], holds: Callable[[Column], bool]) -> float:
    """How much of a component something is true of, as a fraction of its own size."""
    return sum(1 for column in component if holds(column)) / len(component)


def _placed_courses(grid: Grid) -> dict[Column, tuple[int, ...]]:
    """Per column, the courses that hold a placed cell, ascending."""
    columns: dict[Column, list[int]] = {}
    for cell, _ in grid.blocks():
        columns.setdefault((cell.x, cell.z), []).append(cell.y)
    return {column: tuple(sorted(courses)) for column, courses in columns.items()}


def _first_above(placed: dict[Column, tuple[int, ...]], column: Column, y: int) -> int | None:
    """The lowest placed course over a column, or None when the sky is over it."""
    for course in placed.get(column, ()):
        if course > y:
            return course
    return None


def _prism(
    component: frozenset[Column],
    ceilings: dict[Column, int | None],
    y: int,
    frame: Bounds,
) -> set[Cell]:
    """The air the room holds: every column from its own course up to what caps it.

    Up to and not including the first placed cell, so the hall claims up to the floor above it
    and the study claims up into its gable. A column with nothing over it runs to the frame's
    top, which is the honest answer for the minority of open columns a roofed room may have.
    """
    return {
        Cell(x, course, z)
        for x, z in component
        for course in range(y, _cap(ceilings[(x, z)], frame))
    }


def _cap(ceiling: int | None, frame: Bounds) -> int:
    return ceiling if ceiling is not None else frame.max.y + 1


def _boundary(grid: Grid, prism: set[Cell]) -> set[Cell]:
    """Every placed cell six-adjacent to the room: its walls, floor, ceiling and furniture.

    One neighbourhood, which is why a lantern hanging from a ceiling, a lantern standing on a
    floor and a torch on a wall are all found where they sit.
    """
    return {
        neighbour
        for cell in prism
        for neighbour in _neighbours(cell)
        if neighbour in grid and neighbour not in prism
    }


def _neighbours(cell: Cell) -> tuple[Cell, ...]:
    x, y, z = cell
    return (
        Cell(x - 1, y, z),
        Cell(x + 1, y, z),
        Cell(x, y - 1, z),
        Cell(x, y + 1, z),
        Cell(x, y, z - 1),
        Cell(x, y, z + 1),
    )


def _is_door(grid: Grid, registry: Registry, cell: Cell) -> bool:
    """The lower half of a door, classified structurally and not by a primitive's label (D5).

    `ShapeFamily.DOOR` reads the property signature, so a door a blueprint hand-wrote counts the
    same as one a primitive placed. A name the pinned drop has never heard of is not a door
    rather than an error: this package reports and never refuses.
    """
    state = grid.get_block(*cell)
    if not registry.has(state.name):
        return False
    return registry.family(state.name) is ShapeFamily.DOOR and state.get(HALF) == LOWER


def _build(cell: Cell, frame: Bounds) -> Cell:
    return Cell(cell.x - frame.min.x, cell.y - frame.min.y, cell.z - frame.min.z)


def _commonest(votes: Counter[int]) -> int:
    """The course most of a set of columns is capped at, the lowest when two tie.

    `views/levels.py:_commonest`'s doctrine: under a gable every row of a storey is capped at a
    different height and every height ties, so the lowest is the first course over the interior
    and the one a cutaway belongs at.
    """
    return min(votes, key=lambda y: (-votes[y], y))
