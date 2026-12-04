"""Where the storeys are, and where the one default section cuts.

A storey is the floor of a derived room (D17), so `detect_levels` asks `baumeister.rooms` first
and answers from what it finds. What is left here is the headroom heuristic, kept under its own
name as the fallback for a build with no enclosed air, and that is not a consolation prize: a
courtyard, a bridge and a flat sheet have storeys a person reads and no room to derive them
from, and the heuristic is the right answer for all three. `LevelReport.derived` says which of
the two answered, so nobody has to guess from an empty signal.

The heuristic is a pure function of the grid: solid means placed, because air is absence and the
registry's shape families classify by property signature rather than by solidity, which would
put a torch in FULL and a log in OTHER and make a family-based floor test refuse a log floor
while accepting a torch.

D8's signal is "solid cells with two air cells above them", and read literally its largest value
in any closed build is the roof: the top surface has headroom over every one of its cells. This
module adds the one clause D8 leaves out, that something higher in the same column is placed, and
changes nothing else. Without it `build` would render a cutaway of the sky. That clause is also
why the fallback is still trustworthy where it runs: it is the corrected heuristic and not D8's
literal one.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Final

from baumeister.grid import Grid
from baumeister.rooms import derive_rooms
from baumeister.views.space import Axis, BuildSpace, Side

LEVEL_MIN_CELLS: Final = 4
"""The smallest floor that is a place rather than a nook: a 2x2 patch under a ceiling."""

LEVEL_SHARE: Final = 0.1
"""The bar as a fraction of the build's own largest floor, so the rule scales with the build."""

HEADROOM: Final = 2
"""How many air cells a floor cell needs above it to be stood on (D8)."""


@dataclass(frozen=True)
class Level:
    """One detected storey. Every coordinate is build space (D8)."""

    floor_y: int
    plan_y: int
    """The course a plan of this level is read at: floor_y + 1, where walls and openings are."""
    cut_y: int
    """The course a dollhouse cutaway of this level is taken at: the ceiling over it."""
    standing: int
    """How many cells of floor a person can stand on: the footprint of the storey's rooms when
    rooms answered, the headroom count when the heuristic did."""


@dataclass(frozen=True)
class LevelReport:
    """What D12 records as the level detection result."""

    levels: tuple[Level, ...]
    signal: tuple[int, ...]
    """The heuristic's count per y, bottom-up, indexed from build y zero. Empty when rooms
    answered and the heuristic never ran."""
    threshold: int
    derived: bool = False
    """True when the levels are the floors of derived rooms (D17), False when the headroom
    heuristic answered."""


@dataclass(frozen=True)
class Section:
    """The plane one vertical section cuts on, and which half the camera keeps."""

    axis: Axis
    coordinate: int
    """Build space. The cut course itself, which clip_half removes."""
    side: Side


def detect_levels(grid: Grid) -> LevelReport:
    """The storeys of a build: the floors of its derived rooms (D17), or the headroom
    heuristic's answer when no room was derived.

    Room-derived is preferred because a room knows what a storey is for. The heuristic reads a
    signal and cannot tell a pantry from the hall beside it, and the P2 ledger's stair defect is
    what that costs. Raises EmptyBuild on an empty grid, from the fallback, because an empty
    build has no rooms either.
    """
    report = derive_rooms(grid)
    if not report.storeys:
        return levels_by_headroom(grid)
    return LevelReport(
        levels=tuple(
            Level(
                floor_y=storey.floor_y,
                plan_y=storey.plan_y,
                cut_y=storey.cut_y,
                standing=storey.standing,
            )
            for storey in report.storeys
        ),
        signal=(),
        threshold=0,
        derived=True,
    )


def levels_by_headroom(grid: Grid) -> LevelReport:
    """D8's heuristic, with the one clause D8 leaves out. The fallback for a build with no
    rooms (D17), and the right answer for one: a courtyard, a bridge and a flat sheet have
    storeys a person reads and no enclosed air to derive them from.

    A cell counts when it is placed, the HEADROOM cells above it are air, and some cell higher in
    the same column is placed. A level is a local maximum of that count, plateaus collapsed to
    their lowest y, at or above max(LEVEL_MIN_CELLS, LEVEL_SHARE * the largest count).

    The local maximum is what rejects furniture: a torch standing on a floor moves its cell one
    course up, and a count of one or two next to a count of thirty is not a maximum. That is why
    the threshold can stay generous. Raises EmptyBuild on an empty grid.
    """
    space = BuildSpace.of(grid)
    ceilings = _ceilings(grid)
    floor, roof = space.bounds.min.y, space.bounds.max.y
    signal = tuple(len(ceilings.get(y, ())) for y in range(floor, roof + 1))
    threshold = max(LEVEL_MIN_CELLS, round(LEVEL_SHARE * max(signal)))
    levels = tuple(
        Level(
            floor_y=index,
            plan_y=index + 1,
            cut_y=space.build(Axis.Y, _commonest(ceilings[floor + index])),
            standing=signal[index],
        )
        for index in _maxima(signal)
        if signal[index] >= threshold
    )
    return LevelReport(levels=levels, signal=signal, threshold=threshold)


def default_section(grid: Grid) -> Section:
    """The one section `build` renders (D8).

    The cutting plane is perpendicular to the axis the name letters, so the axis is the longer of
    the two horizontal extents, ties going to x because x reads first everywhere in this codebase.
    The coordinate is (extent + 1) // 2, so the kept half holds the middle course, which is where
    a central corridor or a stair usually sits. The side is the positive direction, which is
    content-free and therefore the same for every build, so two builds compare view for view.
    Raises EmptyBuild on an empty grid.
    """
    space = BuildSpace.of(grid)
    across, along = space.extent(Axis.X), space.extent(Axis.Z)
    axis, extent, side = (
        (Axis.Z, along, Side.SOUTH) if along > across else (Axis.X, across, Side.EAST)
    )
    return Section(axis=axis, coordinate=(extent + 1) // 2, side=side)


def _ceilings(grid: Grid) -> dict[int, list[int]]:
    """Per world y, the ceiling over every standing cell at that y.

    A cell stands when it is placed, nothing is in the HEADROOM cells above it, and something is
    placed higher still. That something is the ceiling, and it is the next placed cell in the
    column, because the cells between it and the floor are the headroom.
    """
    columns: dict[tuple[int, int], list[int]] = {}
    for cell, _ in grid.blocks():
        columns.setdefault((cell.x, cell.z), []).append(cell.y)
    standing: dict[int, list[int]] = {}
    for placed in columns.values():
        present = set(placed)
        for index, y in enumerate(placed[:-1]):
            if any(y + above in present for above in range(1, HEADROOM + 1)):
                continue
            standing.setdefault(y, []).append(placed[index + 1])
    return standing


def _maxima(signal: tuple[int, ...]) -> list[int]:
    """The index of every local maximum, a plateau reported at its lowest y.

    Anything outside the build reads as zero, so the bottom course of a build with one storey is
    still a maximum. The lowest y of a plateau is the course a person stands on.
    """
    found: list[int] = []
    start = 0
    while start < len(signal):
        end = start
        while end + 1 < len(signal) and signal[end + 1] == signal[start]:
            end += 1
        below = signal[start - 1] if start > 0 else 0
        above = signal[end + 1] if end + 1 < len(signal) else 0
        if signal[start] > below and signal[start] > above:
            found.append(start)
        start = end + 1
    return found


def _commonest(ceilings: list[int]) -> int:
    """The height most of a level's columns are roofed at, the lowest when two tie."""
    counted = Counter(ceilings)
    return min(counted, key=lambda y: (-counted[y], y))
