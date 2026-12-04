"""The three answers, as pure functions of a grid.

Nothing here reads a file, starts a process or prints. An answer is a value with two parts: the
text, which is the answer and nothing else, and the context, which is provenance the reader needs
and the answer is not. The CLI decides that one goes to stdout and the other to stderr, so a plan
captured to a file is exactly the drawing and a golden compares it byte for byte.

Every coordinate an answer prints or accepts is build space (D8): zero at the build's minimum
corner, the same numbers a view name carries. The grid this is handed is usually one read back out
of `final.schem`, which already sits at the origin, but the conversion is done anyway so the same
functions answer correctly about a finalized grid that is still in world coordinates.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from baumeister.grid import AIR, Cell, Grid
from baumeister.query.errors import QueryError, UnknownLevel
from baumeister.rooms import Room, RoomReport, derive_rooms
from baumeister.views import (
    COUNT_COLUMN,
    TOP_MATERIALS,
    Axis,
    BuildSpace,
    FlatView,
    Level,
    LevelReport,
    Projection,
    detect_levels,
    floor_openings,
    label,
    materials,
    orientations,
    parse_view,
    plan,
    top_materials,
)

GAP: Final = "  "
LABEL_COLUMN: Final = 10
"""How wide the table's first column is: `dimensions`, the longest label there is."""

PLAN_PREFIX: Final = "plan_y"
FIRST_LEVEL: Final = 1
FIRST_ROOM: Final = 1
ORIENTED: Final = "oriented"

ROOM_PREFIX: Final = f"{GAP}{GAP}room "
"""Indented one step past `  level `, so a reader and a `startswith` filter can tell the two
kinds of row apart."""

FLOOR_COURSE: Final = "floor course"
"""The provenance line that names the course under a plan, as a `--view` argument.

The drawing marks where the floor is open; this says which name draws the floor itself, which is
the one thing nothing told a reader before and the reason two defect hunts never asked for it.
"""


@dataclass(frozen=True)
class Answer:
    """What one query command has to say.

    `text` is the answer and goes to stdout on its own, so a plan captured to a file is exactly
    the drawing and a golden can compare it byte for byte. `context` is provenance the reader
    needs and the answer is not: which level was drawn, out of how many. The CLI prints it to
    stderr under the run path.
    """

    text: str
    context: tuple[str, ...] = ()


def plan_answer(grid: Grid, *, level: int | None = None, view: str | None = None) -> Answer:
    """The ASCII plan of one storey (D5), or of the raw course a `plan_yNN` name asks for.

    `level` is the Nth detected level counting from the lowest, one-based, and None means the
    lowest. `view` is a D8 `plan_yNN` name and is exclusive with `level`. The text is exactly
    `Projection.as_text()`, so `query plan` and `views/projection.py` are one drawing and not two.
    Raises UnknownLevel naming every level that does exist, and EmptyBuild on an empty grid.
    """
    space = BuildSpace.of(grid)
    if level is not None and view is not None:
        raise QueryError(
            "--level and --view name the same thing two ways: --level asks for the Nth detected "
            "storey and --view for a raw course. Pass one of them"
        )
    if view is not None:
        return _course(grid, space, _plan_y(space, view))
    report = detect_levels(grid)
    chosen = _level(report, space, level)
    drawn = plan(grid, space.world(Axis.Y, chosen.plan_y))
    ordinal = report.levels.index(chosen) + FIRST_LEVEL
    return Answer(
        text=drawn.as_text(),
        context=_provenance(drawn, f"level {ordinal} of {len(report.levels)}, {drawn.name}"),
    )


def stats_answer(grid: Grid, *, origin: Cell) -> Answer:
    """The build in a table (D5): dimensions, the offset from the blueprint's own coordinates to
    build space, block count, the storeys with their rooms, the material histogram, the top ten
    when the histogram is longer than ten, and the orientation tally.

    `origin` is the blueprint coordinate of build-space (0, 0, 0), which is `RunSource.origin` for
    a grid read back out of a run. The `origin` row prints it negated, as the constant an author
    adds to their own coordinates to get the numbers every other instrument prints.

    A superset of what D12 records at iteration level, no longer its twin. Everything above the
    `oriented` section is the sidecar's own numbers, counted by block name with properties
    dropped; the section below it is the one thing `views.json` does not carry, and it is here
    because a block facing the wrong way changes no count in a material histogram.

    The rooms are the channel step 8's findings point back into, so a room with no lantern
    announces itself here before anything exists to judge it. The `signal` row is printed only
    when the headroom heuristic gave the answer: a signal that decided nothing invites a reader
    to think it did (DP7). `derive_rooms` runs a second time here, beside the one inside
    `detect_levels`, which is a few milliseconds against a second copy of the branch.
    """
    space = BuildSpace.of(grid)
    width, height, length = space.bounds.size
    report = detect_levels(grid)
    interior = derive_rooms(grid) if report.derived else RoomReport(storeys=())
    counts = materials(grid)
    lines = [
        _row("dimensions", f"width {width}, height {height}, length {length}"),
        _row("origin", f"build = blueprint + ({-origin.x}, {-origin.y}, {-origin.z})"),
        _row("blocks", str(len(grid))),
        _row("levels", _levels(report, interior)),
    ]
    if not report.derived:
        lines.append(_row(f"{GAP}signal", " ".join(str(count) for count in report.signal)))
    lines.extend(_storey_rows(grid, space, report, interior))
    lines.append(_row("materials", str(len(counts))))
    lines.extend(_histogram(counts))
    if len(counts) > TOP_MATERIALS:
        lines.append(f"top {TOP_MATERIALS}")
        lines.extend(_histogram(dict(top_materials(counts))))
    pointed = orientations(grid)
    shown = {state: cells for states in pointed.values() for state, cells in states.items()}
    lines.append(_row(ORIENTED, f"{len(pointed)} of {len(counts)} materials, {len(shown)} states"))
    lines.extend(_histogram(shown))
    return Answer(text="\n".join(lines))


def block_answer(grid: Grid, x: int, y: int, z: int) -> Answer:
    """The finalized state of one cell in build space, or that it is air, or that it is outside
    the build and where the build is. Never raises for a coordinate; an answer is an answer."""
    space = BuildSpace.of(grid)
    cell = f"{x} {y} {z}"
    if not _inside(space, x, y, z):
        return Answer(text=f"{cell}{GAP}outside the build, which spans {_span(space)}")
    state = grid.get_block(space.world(Axis.X, x), space.world(Axis.Y, y), space.world(Axis.Z, z))
    if state.name == AIR.name:
        return Answer(text=f"{cell}{GAP}air (nothing is placed there)")
    return Answer(text=f"{cell}{GAP}{state}")


def _course(grid: Grid, space: BuildSpace, y: int) -> Answer:
    drawn = plan(grid, space.world(Axis.Y, y))
    return Answer(
        text=drawn.as_text(),
        context=_provenance(drawn, f"{drawn.name}, a raw course and not a detected level"),
    )


def _plan_y(space: BuildSpace, view: str) -> int:
    """The build y a `plan_yNN` name asks for. Refuses every other name by saying what it is."""
    parsed = parse_view(view)
    if not isinstance(parsed, FlatView) or parsed.y is None:
        raise QueryError(
            f"{view!r} is a view this command cannot draw: --view takes a {PLAN_PREFIX}NN name, "
            f"a raw horizontal course, and this build spans {_axis_span(space, Axis.Y)}. "
            f"Everything else is a picture, drawn by baumeister render"
        )
    return parsed.y


def _level(report: LevelReport, space: BuildSpace, wanted: int | None) -> Level:
    if not report.levels:
        raise UnknownLevel(
            f"no storey was detected in this build, so there is no level to plan; "
            f"ask for a raw course with --view {PLAN_PREFIX}NN, where this build spans "
            f"{_axis_span(space, Axis.Y)}"
        )
    index = (wanted if wanted is not None else FIRST_LEVEL) - FIRST_LEVEL
    if not 0 <= index < len(report.levels):
        raise UnknownLevel(
            f"this build has no level {wanted}; it has {_detected(report.levels)}. "
            f"A raw course is reachable with --view {PLAN_PREFIX}NN"
        )
    return report.levels[index]


def _detected(levels: Sequence[Level]) -> str:
    named = ", ".join(
        f"level {ordinal} at {PLAN_PREFIX}{label(found.plan_y)}"
        for ordinal, found in enumerate(levels, start=FIRST_LEVEL)
    )
    counted = "one level" if len(levels) == 1 else f"{len(levels)} levels"
    return f"{counted}: {named}"


def _levels(report: LevelReport, interior: RoomReport) -> str:
    """Where the storeys came from, said in the row that heads them.

    The two answers read differently on purpose. A reader who sees `2 storeys from 5 rooms`
    knows the interior was measured; one who sees `none detected, threshold 4` knows a signal
    was read and knows which bar it failed, which is the only evidence the fallback has.
    """
    if not report.derived:
        counted = f"{len(report.levels)} detected" if report.levels else "none detected"
        return f"{counted}, threshold {report.threshold}"
    return f"{_counted(len(report.levels), 'storey')} from {_counted(len(interior.rooms), 'room')}"


def _storey_rows(
    grid: Grid, space: BuildSpace, report: LevelReport, interior: RoomReport
) -> list[str]:
    """One row per storey, each followed by one row per room standing on it.

    Rooms are numbered from one across the whole build, bottom storey first, so a later lint
    finding can name room 4 and a reader can find it in this table.
    """
    width = max((len(str(room.cells)) for room in interior.rooms), default=0)
    rows: list[str] = []
    number = FIRST_ROOM
    for ordinal, found in enumerate(report.levels, start=FIRST_LEVEL):
        rows.append(_row(f"{GAP}level {ordinal}", _level_facts(grid, space, found)))
        for room in _standing(interior, ordinal):
            rows.append(_row(f"{ROOM_PREFIX}{number}", _room_facts(room, width)))
            number += 1
    return rows


def _standing(interior: RoomReport, ordinal: int) -> tuple[Room, ...]:
    if ordinal > len(interior.storeys):
        return ()
    return interior.storeys[ordinal - FIRST_LEVEL].rooms


def _room_facts(room: Room, width: int) -> str:
    """One room's row: how big it is, how high, and what step 8 will judge it on."""
    return (
        f"{room.cells:>{width}d} cells, ceiling y {room.ceiling_y}, {room.height} high, "
        f"{_counted(len(room.doors), 'door')}, {_counted(len(room.lights), 'light')}"
    )


def _counted(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


def _level_facts(grid: Grid, space: BuildSpace, level: Level) -> str:
    """One level's row, ending in how many cells of its floor are open.

    Counted by the function the plan's marks come from, so the number here and the number of
    marks in `query plan --level N` are the same number by construction (DP7). This is the flag
    and the plan is the locator: the row says which storey to open, the drawing says which cell.
    """
    openings = floor_openings(grid, space.world(Axis.Y, level.plan_y), frame=space.bounds)
    return (
        f"floor y {level.floor_y}, plan y {level.plan_y}, cut y {level.cut_y}, "
        f"{level.standing} standing, {len(openings)} open"
    )


def _provenance(drawn: Projection, first: str) -> tuple[str, ...]:
    """The context lines a plan carries, the second naming the floor course by its view name.

    Omitted when the drawn course is the build's lowest, because there is no course below to
    point at and a name that draws nothing is worse than no name (DP9).
    """
    if drawn.floor is None or drawn.floor.y is None:
        return (first,)
    return (first, f"{FLOOR_COURSE} {PLAN_PREFIX}{label(drawn.floor.y)}")


def _histogram(counts: Mapping[str, int]) -> list[str]:
    widest = max((len(name) for name in counts), default=0)
    return [f"{GAP}{name:<{widest}}{count:>{COUNT_COLUMN}d}" for name, count in counts.items()]


def _row(heading: str, value: str) -> str:
    return f"{heading:<{LABEL_COLUMN}}{GAP}{value}"


def _inside(space: BuildSpace, x: int, y: int, z: int) -> bool:
    return all(
        0 <= coordinate < space.extent(axis)
        for axis, coordinate in ((Axis.X, x), (Axis.Y, y), (Axis.Z, z))
    )


def _span(space: BuildSpace) -> str:
    return ", ".join(_axis_span(space, axis) for axis in (Axis.X, Axis.Y, Axis.Z))


def _axis_span(space: BuildSpace, axis: Axis) -> str:
    return f"{axis} 0 to {space.extent(axis) - 1}"
