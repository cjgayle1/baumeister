"""The nine judgements, one function each.

Three rules hold them together and each exists because there is a specific way to get it wrong.

**One frame, converted once.** Every coordinate a check produces is build space. The grid a check
reads may be in whatever frame its author chose, so every read goes through `world()` and every
finding comes back through `build()`. It is `rooms/derive.py`'s discipline in reverse, and it is
what keeps a check that reads the grid and a check that reads `Room.footprint` from disagreeing by
a constant offset.

**Structural classification.** A door is a door because `ShapeFamily.DOOR` and `half=lower` say so,
never because a primitive labelled it (D5). A stair is a connector because the registry calls it
stairs. Nothing here reads an event: the one lint number that is about who wrote a cell is the raw
share, and it lives in `raw.py`.

**Judging is counting, and a check never refuses.** An empty grid, a build with no rooms, a block
the pinned drop has never heard of and a storey with no floor are answers. The nine are always all
nine, at zero when they found nothing, because a report whose keys change between builds cannot be
read against the last one.

Floor gaps and unreachable levels are one pass (DP30). `floor_openings` says where a course has
nothing under it and refuses to judge it (`views/floors.py:24`); grouping those cells and asking
each group whether a stair or a ladder climbs the courses between the two storeys is the
subtraction that docstring hands here. A group with a connector is a stairwell, a group without one
is a gap, and a storey with no stairwell at all is unreachable (W2).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from baumeister.finalize.facts import ShapeFacts
from baumeister.grid import Bounds, Cell, Grid
from baumeister.lint.columns import (
    Column,
    anything_above,
    around,
    components,
    flat_order,
    groups,
    placed_courses,
    reading_order,
)
from baumeister.lint.report import Check, CheckName, Finding
from baumeister.lint.support import stands_on
from baumeister.lint.thresholds import CLIMBER_NAMES, FLAT_WALL_RUN, SKIN_SHARE
from baumeister.palette import PaletteTiers, Tier
from baumeister.registry import Registry, ShapeFamily
from baumeister.rooms import Room, RoomReport, Storey
from baumeister.views import floor_openings

CELLS: Final = "cells"
DOORS: Final = "doors"
STOREYS: Final = "storeys"
ROOMS: Final = "rooms"
COLUMNS: Final = "columns"
FACES: Final = "faces"

FACING: Final = "facing"
NAMESPACE: Final = ":"

NORTH: Final = "north"
EAST: Final = "east"
SOUTH: Final = "south"
WEST: Final = "west"
SIDES: Final = (NORTH, EAST, SOUTH, WEST)
ALONG_X: Final = (NORTH, SOUTH)

STEPS: Final[dict[str, tuple[int, int]]] = {
    NORTH: (0, -1),
    SOUTH: (0, 1),
    EAST: (1, 0),
    WEST: (-1, 0),
}
OPPOSITE: Final[dict[str, str]] = {NORTH: SOUTH, SOUTH: NORTH, EAST: WEST, WEST: EAST}

Predicate = Callable[[Room], bool]


class FaceKind(StrEnum):
    """What a flat-wall finding is a face of, decided from the grid and never from a label.

    `WALL` has room air behind it on its own course. `ROOF` is a run mostly made of stairs and
    slabs, which is what a skin, a fascia and a verge are. `FILL` is everything else: solid with
    no room behind it, which is a gable end, a chimney breast, a plinth ring or a terrace edge.
    """

    WALL = "wall"
    ROOF = "roof"
    FILL = "fill"


SKIN_FAMILIES: Final = frozenset({ShapeFamily.STAIRS, ShapeFamily.SLAB})
"""The two shapes a roof skin, a fascia and a verge are made of."""

UNIT: Final[dict[CheckName, str]] = {
    CheckName.FLOATING_BLOCKS: CELLS,
    CheckName.FLOOR_GAPS: CELLS,
    CheckName.UNSUPPORTED_DOORS: DOORS,
    CheckName.UNREACHABLE_LEVELS: STOREYS,
    CheckName.UNLIT_ROOMS: ROOMS,
    CheckName.SEALED_ROOMS: ROOMS,
    CheckName.OFF_PALETTE_BLOCKS: CELLS,
    CheckName.ROOF_COVERAGE: COLUMNS,
    CheckName.FLAT_WALLS: FACES,
}
"""What each check counts. Every one of the nine has a unit and it is its own."""


def nothing() -> tuple[Check, ...]:
    """The nine at zero, which is what a grid with nothing placed in it reports."""
    return tuple(Check(name=name, count=0, unit=UNIT[name], first=()) for name in CheckName)


def world(cell: Cell, frame: Bounds) -> Cell:
    """A build-space cell in the grid's own frame."""
    return Cell(cell.x + frame.min.x, cell.y + frame.min.y, cell.z + frame.min.z)


def build(cell: Cell, frame: Bounds) -> Cell:
    """A cell of the grid's own frame in build space."""
    return Cell(cell.x - frame.min.x, cell.y - frame.min.y, cell.z - frame.min.z)


def floating_blocks(grid: Grid, frame: Bounds, *, limit: int) -> Check:
    """Every placed cell in a component that does not reach the build's lowest course (DP29).

    Connectivity and not a chain of support tests. A support chain flags every roof eave and every
    porch slab, because both hang over the frame's edge with nothing under them, and it would
    report a house a person reads as sound. A floating block is one visibly detached from the
    building, which is what the rubric line means.
    """
    placed = frozenset(cell for cell, _ in grid.blocks())
    findings: list[Finding] = []
    count = 0
    for component in components(placed):
        if any(cell.y == frame.min.y for cell in component):
            continue
        count += len(component)
        lowest = min(component, key=reading_order)
        findings.append(Finding(cell=build(lowest, frame), detail=_amount(len(component), CELLS)))
    name = CheckName.FLOATING_BLOCKS
    return Check(name=name, count=count, unit=UNIT[name], first=_first(findings, limit))


@dataclass(frozen=True)
class Opening:
    """One four-connected group of cells in a storey's floor with nothing under them."""

    storey: int
    """Index into `RoomReport.storeys`, counting 0 from the lowest."""

    plan_y: int
    """The storey's own plan course, in build space: where the group is drawn."""

    columns: frozenset[Column]
    """Build-space (column, row) pairs, which is what `floor_openings` and `Room.footprint`
    both speak."""

    connected: bool
    """Whether a stair or a ladder climbs the courses between this storey's floor and the one
    below it, in the group's own columns or the columns four-adjacent to them (DP30). False for
    the lowest storey, which has nothing below it to be connected to."""


def opening_groups(
    grid: Grid, frame: Bounds, rooms: RoomReport, registry: Registry
) -> tuple[Opening, ...]:
    """Every floor opening inside a room, grouped, and whether each one is a stairwell.

    Scoped to room footprints (DP31): `floor_openings` scans the whole frame, and an opening
    outside every room is a shape decision rather than a hole someone falls through.
    """
    found: list[Opening] = []
    for index, storey in enumerate(rooms.storeys):
        footprint = frozenset(column for room in storey.rooms for column in room.footprint)
        openings = floor_openings(grid, frame.min.y + storey.plan_y, frame=frame) & footprint
        below = rooms.storeys[index - 1] if index else None
        for group in groups(openings):
            found.append(
                Opening(
                    storey=index,
                    plan_y=storey.plan_y,
                    columns=group,
                    connected=below is not None
                    and _climbed(grid, frame, group, below, storey, registry),
                )
            )
    return tuple(found)


def floor_gaps(openings: tuple[Opening, ...], *, limit: int) -> Check:
    """Every opening group in a storey's floor that nothing climbs: a hole, not a stairwell."""
    findings: list[Finding] = []
    count = 0
    for opening in openings:
        if opening.connected:
            continue
        count += len(opening.columns)
        column, row = min(opening.columns, key=flat_order)
        findings.append(
            Finding(
                cell=Cell(column, opening.plan_y, row),
                detail=_amount(len(opening.columns), CELLS),
            )
        )
    name = CheckName.FLOOR_GAPS
    return Check(name=name, count=count, unit=UNIT[name], first=_first(findings, limit))


def unreachable_levels(rooms: RoomReport, openings: tuple[Opening, ...], *, limit: int) -> Check:
    """Every storey above the lowest whose floor holds no stairwell (D17, W2).

    A bare opening is not a connector. If it were, a hole in a floor would prove the storey above
    it reachable, and this check and the floor-gap check would contradict each other on the same
    cell.
    """
    climbed = {opening.storey for opening in openings if opening.connected}
    findings: list[Finding] = []
    for index, storey in enumerate(rooms.storeys):
        if index == 0 or index in climbed:
            continue
        detail = f"storey {index + 1}, no stair or ladder up from storey {index}"
        findings.append(Finding(cell=_storey_cell(storey), detail=detail))
    name = CheckName.UNREACHABLE_LEVELS
    return Check(name=name, count=len(findings), unit=UNIT[name], first=_first(findings, limit))


def unsupported_doors(
    grid: Grid,
    frame: Bounds,
    rooms: RoomReport,
    registry: Registry,
    facts: ShapeFacts,
    *,
    limit: int,
) -> Check:
    """Every door with nothing to stand on to one side or the other.

    A door between two rooms is in both rooms' `doors`, because it is, so the doors are gathered
    into one set and each is judged once. The two sides are along the door's own `facing` axis,
    and a side is standable when the cell under it offers a top face (DP18).
    """
    numbers = _door_rooms(rooms)
    findings: list[Finding] = []
    for cell in sorted({door for room in rooms.rooms for door in room.doors}, key=reading_order):
        facing = grid.get_block(*world(cell, frame)).get(FACING)
        if facing not in STEPS:
            continue
        at = world(cell, frame)
        missing = [
            side
            for side in (facing, OPPOSITE[facing])
            if not _standable(grid, at, STEPS[side], registry, facts)
        ]
        if not missing:
            continue
        detail = f"room {numbers[cell]}, nothing to stand on {_listed(missing)}"
        findings.append(Finding(cell=cell, detail=detail))
    name = CheckName.UNSUPPORTED_DOORS
    return Check(name=name, count=len(findings), unit=UNIT[name], first=_first(findings, limit))


def unlit_rooms(rooms: RoomReport, *, limit: int) -> Check:
    """Every room with no light-emitting block in it (D17).

    The tier file's `light` group is the whole definition: no registry table carries luminance,
    and D17 rules out a light-level computation.
    """
    return _judged(CheckName.UNLIT_ROOMS, rooms, lambda room: not room.lights, limit)


def sealed_rooms(rooms: RoomReport, openings: tuple[Opening, ...], *, limit: int) -> Check:
    """Every room with no way into it at all: no door on its boundary and no floor opening into
    it (D17).

    Not "no door". A loft reached by an open stairwell has no door on its boundary and is not
    sealed, and reporting it would make a lint-clean cottage with an upper storey impossible to
    write. A floor opening counts from either side: a hole in a room's own floor is a way in from
    below, and a hole in the floor above it, over its own footprint, is a way in from above.
    `opening_groups` has already scoped the openings to room footprints, and `unreachable_levels`
    reads the same tuple, so the two checks that judge reachability cannot disagree about one
    room.
    """
    opened = _opened_rooms(rooms, openings)
    findings = [
        Finding(cell=_room_cell(room), detail=f"room {number}")
        for number, room in _numbered(rooms)
        if not room.doors and number not in opened
    ]
    name = CheckName.SEALED_ROOMS
    return Check(name=name, count=len(findings), unit=UNIT[name], first=_first(findings, limit))


def off_palette_blocks(grid: Grid, frame: Bounds, tiers: PaletteTiers, *, limit: int) -> Check:
    """Every placed cell whose block is in neither listed tier (D17, W1).

    The tiers half of D17's "outside the chosen palette or outside the allowed tiers", and only
    that half: nothing retains which `MaterialSet` drew a cell once a build has finished
    (`api/materials.py:119`), so the chosen-palette half is not a question a finished run can
    answer.
    """
    findings: list[Finding] = []
    count = 0
    for cell, state in grid.blocks():
        if tiers.tier(state.name) is not Tier.OFF:
            continue
        count += 1
        findings.append(Finding(cell=build(cell, frame), detail=state.name))
    name = CheckName.OFF_PALETTE_BLOCKS
    return Check(name=name, count=count, unit=UNIT[name], first=_first(findings, limit))


def roof_coverage(grid: Grid, frame: Bounds, rooms: RoomReport, *, limit: int) -> Check:
    """Every column of a room with nothing placed anywhere above it: interior open to the sky.

    A floor above is itself a placed course, so a room under another room is covered and only
    genuine sky is a finding.
    """
    courses = placed_courses(grid)
    findings: list[Finding] = []
    count = 0
    for number, room in _numbered(rooms):
        for column, row in sorted(room.footprint, key=flat_order):
            here = (column + frame.min.x, row + frame.min.z)
            if anything_above(courses, here, room.plan_y + frame.min.y):
                continue
            count += 1
            findings.append(Finding(cell=Cell(column, room.plan_y, row), detail=f"room {number}"))
    name = CheckName.ROOF_COVERAGE
    return Check(name=name, count=count, unit=UNIT[name], first=_first(findings, limit))


def flat_walls(
    grid: Grid, frame: Bounds, rooms: RoomReport, registry: Registry, *, limit: int
) -> Check:
    """Every exterior run longer than FLAT_WALL_RUN at one depth, per side and per course (DP32).

    The depth profile of a side is, for every position along it, how far in the first placed cell
    is. A stretch of positions at one depth is wall with no relief in it, and a stretch longer than
    the hand-set threshold is what the rubric calls a flat wall.

    Only the courses a person stands in are read, `plan_y` to `cut_y - 1` of each storey. Those
    courses hold roof slopes, plinth rings, gable fill and terrace edges as well as walls, so every
    finding names which of the three it is (`FaceKind`) and the depth it sits at, and a reader can
    tell a roof course from a wall without building the thing again. Identical runs on courses that
    sit on top of each other merge into one finding at the lowest, so a three-storey blank
    elevation is one finding and not thirty, and the kind is the lowest course's kind.
    """
    width, _, length = frame.size
    runs: dict[tuple[str, int, int, int], set[int]] = {}
    for y in sorted({y for storey in rooms.storeys for y in range(storey.plan_y, storey.cut_y)}):
        for side in SIDES:
            for start, end, depth in _runs(_profile(grid, frame, side, y, width, length)):
                runs.setdefault((side, start, end, depth), set()).add(y)
    findings: list[Finding] = []
    for (side, start, end, depth), courses in runs.items():
        for lowest in _stacks(courses):
            kind = _face_kind(
                grid, frame, rooms, registry, side, start, end, depth, lowest, width, length
            )
            findings.append(
                Finding(
                    cell=_face(side, start, depth, lowest, width, length),
                    detail=f"{side} {kind} face, {end - start + 1} long at depth {depth}",
                )
            )
    name = CheckName.FLAT_WALLS
    return Check(name=name, count=len(findings), unit=UNIT[name], first=_first(findings, limit))


def _face_kind(
    grid: Grid,
    frame: Bounds,
    rooms: RoomReport,
    registry: Registry,
    side: str,
    start: int,
    end: int,
    depth: int,
    y: int,
    width: int,
    length: int,
) -> FaceKind:
    """What a run is a face of, read off the grid and the derived rooms.

    Roof is asked first, because a roof course over a knee wall has room air behind it and is
    still a roof course. A wall is a run with room air behind it: walking inward from the face
    cell at its own course, the first cell nobody placed stands in a room of the storey that
    course falls in. Anything else is fill.
    """
    positions = range(start, end + 1)
    skin = sum(
        _skin(grid, frame, _face(side, position, depth, y, width, length), registry)
        for position in positions
    )
    if skin > len(positions) * SKIN_SHARE:
        return FaceKind.ROOF
    inside = _standing(rooms, y)
    into = length if side in ALONG_X else width
    for position in positions:
        behind = _behind(grid, frame, side, position, depth, y, into, width, length)
        if behind is not None and (behind.x, behind.z) in inside:
            return FaceKind.WALL
    return FaceKind.FILL


def _skin(grid: Grid, frame: Bounds, cell: Cell, registry: Registry) -> bool:
    """Whether that cell is one of the shapes a roof skin is made of."""
    name = grid.get_block(*world(cell, frame)).name
    return registry.has(name) and registry.family(name) in SKIN_FAMILIES


def _behind(
    grid: Grid,
    frame: Bounds,
    side: str,
    position: int,
    depth: int,
    y: int,
    into: int,
    width: int,
    length: int,
) -> Cell | None:
    """The first cell nobody placed, walking inward from the face cell along its own course."""
    for step in range(depth + 1, into):
        cell = _face(side, position, step, y, width, length)
        if world(cell, frame) not in grid:
            return cell
    return None


def _standing(rooms: RoomReport, y: int) -> frozenset[Column]:
    """Every column a room of the storey that course falls in stands on."""
    return frozenset(
        column
        for storey in rooms.storeys
        if storey.plan_y <= y < storey.cut_y
        for room in storey.rooms
        for column in room.footprint
    )


def _profile(
    grid: Grid, frame: Bounds, side: str, y: int, width: int, length: int
) -> tuple[int | None, ...]:
    """How far in the first placed cell is, for every position along one side of one course."""
    across = width if side in ALONG_X else length
    into = length if side in ALONG_X else width
    return tuple(
        _depth(grid, frame, side, position, y, into, width, length) for position in range(across)
    )


def _depth(
    grid: Grid, frame: Bounds, side: str, position: int, y: int, into: int, width: int, length: int
) -> int | None:
    for step in range(into):
        if world(_face(side, position, step, y, width, length), frame) in grid:
            return step
    return None


def _face(side: str, position: int, depth: int, y: int, width: int, length: int) -> Cell:
    """The cell `depth` in from one side, `position` along it, in build space."""
    if side == NORTH:
        return Cell(position, y, depth)
    if side == SOUTH:
        return Cell(position, y, length - 1 - depth)
    if side == WEST:
        return Cell(depth, y, position)
    return Cell(width - 1 - depth, y, position)


def _runs(profile: tuple[int | None, ...]) -> list[tuple[int, int, int]]:
    """Maximal runs of one depth longer than FLAT_WALL_RUN, as (start, end, depth)."""
    found: list[tuple[int, int, int]] = []
    start = 0
    while start < len(profile):
        depth = profile[start]
        end = start
        while end + 1 < len(profile) and profile[end + 1] == depth:
            end += 1
        if depth is not None and end - start + 1 > FLAT_WALL_RUN:
            found.append((start, end, depth))
        start = end + 1
    return found


def _stacks(courses: set[int]) -> list[int]:
    """The lowest course of every stack of courses that sit directly on top of each other."""
    return [course for course in sorted(courses) if course - 1 not in courses]


def _climbed(
    grid: Grid,
    frame: Bounds,
    group: frozenset[Column],
    below: Storey,
    storey: Storey,
    registry: Registry,
) -> bool:
    """Whether a stair or a ladder stands in the group's columns, or beside them, between the two
    storeys' floors.

    The four-adjacent columns count too, so a ladder mounted on the wall of a shaft is a connector
    for the shaft it climbs.
    """
    candidates = {column for one in group for column in (one, *around(one))}
    for column, row in candidates:
        for y in range(below.floor_y + 1, storey.floor_y + 1):
            state = grid.get_block(*world(Cell(column, y, row), frame))
            if not registry.has(state.name):
                continue
            if registry.family(state.name) is ShapeFamily.STAIRS:
                return True
            if state.name.rpartition(NAMESPACE)[2] in CLIMBER_NAMES:
                return True
    return False


def _standable(
    grid: Grid, door: Cell, step: tuple[int, int], registry: Registry, facts: ShapeFacts
) -> bool:
    under = Cell(door.x + step[0], door.y - 1, door.z + step[1])
    return stands_on(grid.get_block(*under), registry, facts)


def _opened_rooms(rooms: RoomReport, openings: tuple[Opening, ...]) -> frozenset[int]:
    """The number of every room a floor opening is a way into, counted from either side.

    An opening in a storey's floor is a way in from below for the rooms of that storey it sits
    inside, and a way in from above for the rooms of the storey under it whose footprint it sits
    over.
    """
    per_storey: dict[int, tuple[tuple[int, Room], ...]] = {}
    numbered = iter(_numbered(rooms))
    for index, storey in enumerate(rooms.storeys):
        per_storey[index] = tuple(next(numbered) for _ in storey.rooms)
    opened: set[int] = set()
    for opening in openings:
        for index in (opening.storey, opening.storey - 1):
            for number, room in per_storey.get(index, ()):
                if room.footprint & opening.columns:
                    opened.add(number)
    return frozenset(opened)


def _judged(name: CheckName, rooms: RoomReport, holds: Predicate, limit: int) -> Check:
    findings = [
        Finding(cell=_room_cell(room), detail=f"room {number}")
        for number, room in _numbered(rooms)
        if holds(room)
    ]
    return Check(name=name, count=len(findings), unit=UNIT[name], first=_first(findings, limit))


def _numbered(rooms: RoomReport) -> tuple[tuple[int, Room], ...]:
    """Every room with the number `query stats` gives it, counting 1 from the lowest storey."""
    return tuple(enumerate(rooms.rooms, start=1))


def _door_rooms(rooms: RoomReport) -> dict[Cell, int]:
    """Which room to name for a door. A door in two rooms is named for the lower-numbered one."""
    numbers: dict[Cell, int] = {}
    for number, room in _numbered(rooms):
        for door in room.doors:
            numbers.setdefault(door, number)
    return numbers


def _room_cell(room: Room) -> Cell:
    """Where a whole-room finding points: the room's own reading-order-first plan cell."""
    column, row = min(room.footprint, key=flat_order)
    return Cell(column, room.plan_y, row)


def _storey_cell(storey: Storey) -> Cell:
    """Where a whole-storey finding points: the first plan cell of its first room."""
    if not storey.rooms:
        return Cell(0, storey.plan_y, 0)
    return min((_room_cell(room) for room in storey.rooms), key=reading_order)


def _first(findings: list[Finding], limit: int) -> tuple[Finding, ...]:
    ordered = sorted(findings, key=lambda finding: reading_order(finding.cell))
    return tuple(ordered) if limit <= 0 else tuple(ordered[:limit])


def _amount(count: int, unit: str) -> str:
    return f"{count} {unit if count != 1 else unit[:-1]}"


def _listed(values: list[str]) -> str:
    return " and ".join(values)
