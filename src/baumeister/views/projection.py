"""The build drawn flat: one floor plan, four elevations, and the text a person reads them in.

A `Projection` is a rectangle of block states plus the build-space coordinate of every column
and every row. It knows nothing about text or pixels. Both renderings read it and each keys
itself: the ASCII plan by shown state, so a stair facing the wrong way is a different letter in a
nameable cell, and the diagrammatic PNG by material name, because colour has no legend beside it
and two facings of one block would be two similar colours nobody can name (DP8). Holding the name
rather than the state was the lossy step, so the rectangle holds the state and each rendering
throws away what it does not need.

A projection is drawn in a frame, which defaults to the grid's own bounds but can be given. That
is the design point worth spelling: an elevation of a section drawn in the unclipped build's box
overlays the plain elevation cell for cell, and without it every clip would shift the image and
two views of one build would stop comparing (D7).

Handedness is the thing this module is most likely to get backwards, and the elevation goldens
are where it is caught. Minecraft is +x east, +y up, +z south, so standing north of a building
and facing south, east is on your left.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from baumeister.block import BlockState
from baumeister.grid import AIR, Bounds, Grid
from baumeister.views.errors import EmptyBuild
from baumeister.views.floors import Floor, floor_openings
from baumeister.views.orientation import ORIENTATION_LABEL, shown_state
from baumeister.views.space import Axis, BuildSpace, Side, label

ALPHABET: Final = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
AIR_CHARACTER: Final = "."
OVERFLOW_CHARACTER: Final = "?"
AIR_LEGEND: Final = "air"

FLOOR_CHARACTER: Final = "*"
"""A cell with nothing under it. Outside ALPHABET, so it cannot collide with a letter, and
deliberately not a character that reads as an alarm: a stairwell is an opening too."""

FLOOR_LEGEND: Final = "floor at y {y}: {opening}"
FLOOR_LOWEST: Final = "floor: nothing below this course, which is the build's lowest"
"""The two floor lines. One of them is on every plan and neither is on an elevation, so a reader
can always tell a floor that was checked and found whole from one that was never looked at."""

FLOOR_NONE: Final = "none open"
FLOOR_ONE: Final = "1 cell open"
FLOOR_MANY: Final = "{count} cells open"
"""How the count is spelled. Inside the phrase rather than in the legend's count column, because
a plan's openings are not a material and a row of them would move every material row right."""

GUTTER_GAP: Final = "  "
COUNT_COLUMN: Final = 10
"""How wide the legend's count field is: ten digits, so no real build moves the column."""

LETTER_CEILING: Final = len(ALPHABET)
"""62 distinct shown states in one drawing, because a cell is one character.

Past it the drawing collapses to one letter per material and says so, rather than collapsing some
families and not others: the same block reading two ways in one picture is worse than the
orientation channel being off for that picture, and `?` on the cells that matter says nothing at
all. Measured worst case on a real build is 24 (`gate_p2`), so this is a stated bound and not a
behaviour anyone meets. `views/diagram.py` guards its palette the same way.
"""

LEGEND: Final = "legend"
LEGEND_ORIENTED: Final = f"{LEGEND}{GUTTER_GAP}orientation: {ORIENTATION_LABEL}"
LEGEND_COLLAPSED: Final = (
    f"{LEGEND}{GUTTER_GAP}orientation collapsed: {{states}} states, {{letters}} letters"
)
"""The three legend headers. The bare one is what a drawing carrying no shown property keeps, so
such a drawing is byte for byte what it was before orientation existed."""

_HEADINGS: Final = {
    Side.NORTH: ("x west", "y down"),
    Side.SOUTH: ("x east", "y down"),
    Side.EAST: ("z north", "y down"),
    Side.WEST: ("z south", "y down"),
}


@dataclass(frozen=True)
class Projection:
    """A flat rectangle of block states, with the build-space coordinate of every column
    and row.

    Drawn in a frame rather than in its own bounds, so a projection of a clipped grid overlays
    the same projection of the whole build cell for cell (D7).
    """

    name: str
    cells: tuple[tuple[BlockState, ...], ...]
    """Rows top to bottom, each row left to right. AIR for an empty cell."""
    columns: tuple[int, ...]
    rows: tuple[int, ...]
    horizontal: str
    """What lies to the right, as the header spells it: "x east", "z north"."""
    vertical: str
    """What lies below: "z south", "y down"."""
    floor: Floor | None = None
    """What is under a plan, or None for a drawing that has no "under": an elevation, a section,
    a rectangle built by hand."""

    def materials(self) -> tuple[str, ...]:
        """Every non-air block name, ascending. What the diagram colours by."""
        return tuple(self._tally(_material))

    def states(self) -> tuple[str, ...]:
        """Every distinct non-air shown state, ascending. What the letters key on.

        Ascending over the state text puts every state of one block next to its siblings in the
        legend and gives them consecutive letters, which is what makes the odd one out easy to
        see once the reader is in the legend.
        """
        return tuple(self._tally(shown_state))

    def counts(self) -> Mapping[str, int]:
        """How many cells each shown state covers, in `states()` order."""
        return self._tally(shown_state)

    def as_text(self) -> str:
        """The ASCII plan (D5): a coordinate-ruled character grid and a legend.

        The ruler carries the real coordinate of every column, one line per digit, most
        significant first, so an elevation whose columns descend reads 9876543210 and a reader
        never has to trust the header alone about which way round the picture is.

        One letter per shown state, so a row of stairs with one member facing the other way is
        one odd letter in a nameable cell. Past LETTER_CEILING states the drawing collapses back
        to one letter per material and the header says so.

        A plan also says what is under it: a cell with nothing beneath is FLOOR_CHARACTER instead
        of air, and one legend line names the course below and counts its openings. A placed cell
        keeps its letter always, because a block with nothing under it is not a cell you can fall
        through, and the elevations and the cutaways are where that is seen.
        """
        by_material = self._tally(_material)
        by_state = self._tally(shown_state)
        collapsed = len(by_state) > LETTER_CEILING
        counts = by_material if collapsed else by_state
        key = _material if collapsed else shown_state
        characters = _characters(tuple(counts))
        gutter = max(len(label(row)) for row in self.rows)
        digits = max(len(label(column)) for column in self.columns)
        ruled = [f"{column:0{digits}d}" for column in self.columns]
        lines = [
            f"{self.name}{GUTTER_GAP}{len(self.columns)} x {len(self.rows)}"
            f"{GUTTER_GAP}{self.horizontal}, {self.vertical}",
            "",
        ]
        for place in range(digits):
            lines.append(" " * gutter + GUTTER_GAP + "".join(text[place] for text in ruled))
        openings: frozenset[tuple[int, int]] = (
            self.floor.openings if self.floor is not None else frozenset()
        )
        for row, cells in zip(self.rows, self.cells, strict=True):
            open_here = {column for column, marked in openings if marked == row}
            drawn = "".join(
                FLOOR_CHARACTER
                if column in open_here and state.name == AIR.name
                else characters.get(key(state), AIR_CHARACTER)
                for column, state in zip(self.columns, cells, strict=True)
            )
            lines.append(f"{row:0{gutter}d}{GUTTER_GAP}{drawn}")
        heading = _heading(tuple(by_material), tuple(by_state))
        lines.extend(("", heading, f"{GUTTER_GAP}{AIR_CHARACTER}{GUTTER_GAP}{AIR_LEGEND}"))
        if self.floor is not None:
            lines.append(_floor_line(self.floor))
        widest = max((len(name) for name in counts), default=0)
        for name, count in counts.items():
            lines.append(
                f"{GUTTER_GAP}{characters[name]}{GUTTER_GAP}"
                f"{name:<{widest}}{count:>{COUNT_COLUMN}d}"
            )
        return "\n".join(lines)

    def _tally(self, key: Callable[[BlockState], str], /) -> dict[str, int]:
        """How many cells each key covers, ascending by key. One counter, two keyings."""
        tally: dict[str, int] = {}
        for row in self.cells:
            for state in row:
                if state.name == AIR.name:
                    continue
                keyed = key(state)
                tally[keyed] = tally.get(keyed, 0) + 1
        return dict(sorted(tally.items()))


def plan(grid: Grid, y: int, *, frame: Bounds | None = None) -> Projection:
    """The horizontal slice at world y, north at the top and east to the right."""
    bounds = _frame(grid, frame)
    space = BuildSpace(bounds)
    width, _, length = bounds.size
    columns = tuple(range(width))
    rows = tuple(range(length))
    cells = tuple(
        tuple(grid.get_block(bounds.min.x + column, y, bounds.min.z + row) for column in columns)
        for row in rows
    )
    below = y - 1
    return Projection(
        name=f"plan_y{label(space.build(Axis.Y, y))}",
        cells=cells,
        columns=columns,
        rows=rows,
        horizontal="x east",
        vertical="z south",
        floor=Floor(
            y=space.build(Axis.Y, below) if below >= bounds.min.y else None,
            openings=floor_openings(grid, y, frame=bounds),
        ),
    )


def elevation(grid: Grid, side: Side, *, frame: Bounds | None = None) -> Projection:
    """The build seen straight on from a side: the first placed cell along each sight line."""
    bounds = _frame(grid, frame)
    width, height, length = bounds.size
    across = width if side.axis is Axis.Z else length
    columns = tuple(range(across)) if _ascends(side) else tuple(reversed(range(across)))
    rows = tuple(reversed(range(height)))
    depth = _depth(bounds, side)
    horizontal, vertical = _HEADINGS[side]
    cells = tuple(
        tuple(_nearest(grid, bounds, side, column, row, depth) for column in columns)
        for row in rows
    )
    return Projection(
        name=f"elev_{side.value}",
        cells=cells,
        columns=columns,
        rows=rows,
        horizontal=horizontal,
        vertical=vertical,
    )


def _frame(grid: Grid, given: Bounds | None) -> Bounds:
    if given is not None:
        return given
    bounds = grid.bounds()
    if bounds is None:
        raise EmptyBuild(
            "nothing is placed, so there is no box to draw a projection in; build something, "
            "or pass the frame of the build this grid was clipped out of"
        )
    return bounds


def _ascends(side: Side) -> bool:
    """Whether the columns run in the axis's positive direction, left to right.

    The handedness table in one line. Facing south from the north, east is on your left, so the
    north elevation's columns descend; facing west from the east, north is on your right, so the
    east elevation's columns descend too.
    """
    return side in (Side.SOUTH, Side.WEST)


def _depth(bounds: Bounds, side: Side) -> Sequence[int]:
    """The sight line from the camera inward, near to far."""
    if side.axis is Axis.Z:
        line = range(bounds.min.z, bounds.max.z + 1)
        return line if side is Side.NORTH else list(reversed(line))
    line = range(bounds.min.x, bounds.max.x + 1)
    return line if side is Side.WEST else list(reversed(line))


def _nearest(
    grid: Grid, bounds: Bounds, side: Side, column: int, row: int, depth: Sequence[int]
) -> BlockState:
    y = bounds.min.y + row
    for along in depth:
        if side.axis is Axis.Z:
            state = grid.get_block(bounds.min.x + column, y, along)
        else:
            state = grid.get_block(along, y, bounds.min.z + column)
        if state.name != AIR.name:
            return state
    return AIR


def _material(state: BlockState) -> str:
    return state.name


def _floor_line(floor: Floor) -> str:
    """The one line a plan always carries about the course beneath it.

    Printed whether or not anything is open, and printed when there is nothing below at all, so a
    reader can tell a floor that was checked and found whole from one that was never looked at.
    That distinction is the whole reason this line exists.
    """
    if floor.y is None:
        said = FLOOR_LOWEST
    else:
        said = FLOOR_LEGEND.format(y=label(floor.y), opening=_opening(len(floor.openings)))
    return f"{GUTTER_GAP}{FLOOR_CHARACTER}{GUTTER_GAP}{said}"


def _opening(count: int) -> str:
    if count == 0:
        return FLOOR_NONE
    if count == 1:
        return FLOOR_ONE
    return FLOOR_MANY.format(count=count)


def _heading(materials: Sequence[str], states: Sequence[str]) -> str:
    """Which of the three legend headers this drawing gets.

    A drawing where no cell carries a shown property has one shown state per material, so it
    keeps the bare header and is byte for byte what it was before orientation existed. That case
    is tested first, so a wide drawing of plain blocks is never reported as a collapse it did not
    need.
    """
    if tuple(states) == tuple(materials):
        return LEGEND
    if len(states) > LETTER_CEILING:
        return LEGEND_COLLAPSED.format(states=len(states), letters=len(materials))
    return LEGEND_ORIENTED


def _characters(keys: Sequence[str]) -> dict[str, str]:
    """One character per legend key, assigned in ascending order.

    Sequential and not hashed, so a legend reads a b c d down the page. Past the alphabet every
    remaining key shares OVERFLOW_CHARACTER, which no horizontal slice of a real build reaches.
    """
    return {
        key: ALPHABET[index] if index < len(ALPHABET) else OVERFLOW_CHARACTER
        for index, key in enumerate(keys)
    }
