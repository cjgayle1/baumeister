"""Dressed openings: a hole in a wall with the lintel, jambs, sill and shutters that make it read
as a window or a door, and a row of them spaced along a face with bays kept clear for a door.

`window` makes a hole. What a builder puts in a wall is a dressed opening, and the early cottage's
author wrote one as a 25-line helper taking both an `outward` and an `along` direction and doing
`abs()` arithmetic on their steps to work on all four walls. `framed_opening` is that helper with
the arithmetic inside it, and `window_row` lays several along a face around the reserved bays,
which is the one thing `window_grid` could not do for that author.

`Face` is the arithmetic, stated once for the whole package. A face is a region one cell thick
on the axis `outward` names; its run is the other horizontal axis, and every cell in it has a
position along the run, a course, and a neighbour one step outward or inward. The depth module
reads faces through the same value, so the four walls are handled in one place and nowhere else.

The frame reaches around the hole rather than sitting inside it, because the author thinks "the
hole is here, dress it", and a hole is what `window_grid` and `window_row` hand back, so the value
chains. Orientation states a frame owns are written by the technique, the way `door` writes
`half` and a roof writes `facing`: they are read off the registry's property table and never
written to a block that does not carry them, so a full-block frame stays a plain block.

`window_row` lays out with `offsets`, the same arithmetic `window_grid` uses, so the two never
disagree about where a centred opening lands. The bays cut the band into stretches and each
stretch is centred on its own, which is how a wall with a door and an outshot in it is actually
laid out. A stretch that cannot hold one opening is refused and never dropped, because an author
who asked for two windows and got one has no way to find that out from the return value.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.interior import place
from baumeister.api.massing import beam, pillar
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.openings import GLAZING, BadOpening, offsets, window
from baumeister.api.orientation import carries, oriented
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import technique
from baumeister.api.techniques import bays
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell

ACROSS_X: Final = "x"
ACROSS_Z: Final = "z"
AXIS: Final = "axis"
UPRIGHT: Final = "y"
SLAB_TYPE: Final = "type"
TOP: Final = "top"
FACING: Final = "facing"
OPEN: Final = "open"
OPENED: Final = "true"
FRAME_REACH: Final = 1
"""How far a frame reaches past the hole in the wall plane and outward, in cells."""


@dataclass(frozen=True)
class Face:
    """A one-cell-thick region read against the direction it looks: which axis it runs along,
    which it is thin on, and the cell one step outward or inward from any of its cells."""

    region: Region
    outward: Direction

    @classmethod
    def of(cls, region: Region, outward: Direction, refuse: type[ApiError], what: str) -> Face:
        if outward not in HORIZONTAL:
            raise refuse(
                f"{what} looks out of one of the four walls, and outward is {outward}; it is one "
                f"of {', '.join(HORIZONTAL)}, the way the face looks away from the building"
            )
        thin = _thin(outward)
        thickness = region.width if thin == ACROSS_X else region.length
        if thickness != 1:
            raise refuse(
                f"{what} sits in a wall one cell thick on the axis it looks along, and this "
                f"region is {region.size} (width, height, length), {thickness} cells thick on "
                f"{thin}; hand it one face of the shell, such as region.face(Direction."
                f"{outward.name})"
            )
        return cls(region=region, outward=outward)

    @property
    def along(self) -> str:
        """The axis the wall runs along: x for a face looking north or south, else z."""
        return ACROSS_Z if _thin(self.outward) == ACROSS_X else ACROSS_X

    @property
    def plane(self) -> int:
        """Where the wall sits on the thin axis."""
        return self.region.min.x if _thin(self.outward) == ACROSS_X else self.region.min.z

    def span(self) -> tuple[int, int]:
        """The lowest and highest position along the run, both inside the face."""
        if self.along == ACROSS_X:
            return self.region.min.x, self.region.max.x
        return self.region.min.z, self.region.max.z

    def at(self, position: int, y: int) -> Cell:
        """The cell in the wall plane at that position along the run and that course."""
        if self.along == ACROSS_X:
            return Cell(position, y, self.plane)
        return Cell(self.plane, y, position)

    def box(self, low: int, high: int, low_y: int, high_y: int) -> Region:
        """The one-cell-thick box in the wall plane between two positions and two courses."""
        return Region.corners(self.at(low, low_y), self.at(high, high_y))

    def outside(self, cell: Cell, steps: int = 1) -> Cell:
        """`steps` cells outward of `cell`; a negative count goes inward."""
        dx, _, dz = self.outward.step
        return Cell(cell.x + dx * steps, cell.y, cell.z + dz * steps)

    def inside(self, cell: Cell, steps: int = 1) -> Cell:
        """`steps` cells inward of `cell`, into the building."""
        return self.outside(cell, -steps)

    def holds(self, position: int) -> bool:
        """Whether that position along the run is inside the face."""
        low, high = self.span()
        return low <= position <= high


@technique
def framed_opening(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    glazing: Materials | None = GLAZING,
    shutters: Materials | None = None,
    sill: bool = True,
) -> Region:
    """Glazing, lintel, jambs, sill and shutters in one call over the hole `region` names.

    `region` is the hole and `outward` is the way it looks out of the wall, one of the four
    horizontal directions; the region is one cell thick on that axis. The frame reaches one cell
    around the hole and one cell outward: two jambs and a lintel from `primary`, a sill standing
    one cell proud from `secondary`. `glazing` fills the hole as `window` takes it;
    `glazing=None` dresses a hole that is already something, such as a door. `shutters` stands
    one open leaf each side of the hole, at every course of it; a trapdoor is the usual leaf.

    The sill is right under a window and at a front door, where it makes a threshold step, and
    wrong in the middle of a room, where it stands a slab up in the floor. `sill=False` lays
    none, and `doorway` cuts an interior opening that never had one.

    Orientation is written for you where the block carries it: a log lintel gets its grain along
    the opening and a log jamb stands upright, a slab sill is `type=top` so it sits flush under
    the glazing, and a shutter faces outward and stands open. Those win over the block string.
    Returns the box from the sill course to the lintel and one cell outward, which is everything
    the call may have written.
    """
    face = Face.of(region, outward, BadOpening, "a framed opening")
    frame = MaterialSet.of(materials)
    low, high = face.span()
    low_y, high_y = region.min.y, region.max.y
    if glazing is not None:
        window(b, region, glazing)
    for side in (low - FRAME_REACH, high + FRAME_REACH):
        jamb = face.box(side, side, low_y, high_y)
        pillar(b, jamb, oriented(frame, Role.PRIMARY, AXIS, UPRIGHT))
    lintel = face.box(low - FRAME_REACH, high + FRAME_REACH, high_y + 1, high_y + 1)
    beam(b, lintel, oriented(frame, Role.PRIMARY, AXIS, face.along))
    if sill:
        course = face.box(low - FRAME_REACH, high + FRAME_REACH, low_y - 1, low_y - 1)
        beam(
            b, _shifted(face, course, FRAME_REACH), oriented(frame, Role.SECONDARY, SLAB_TYPE, TOP)
        )
    if shutters is not None:
        leaves = MaterialSet.of(shutters)
        for side in (low - FRAME_REACH, high + FRAME_REACH):
            for y in range(low_y, high_y + 1):
                _shutter(b, face.outside(face.at(side, y), FRAME_REACH), leaves, outward)
    return Region.corners(
        face.at(low - FRAME_REACH, low_y - 1),
        face.outside(face.at(high + FRAME_REACH, high_y + 1), FRAME_REACH),
    )


@technique
def window_row(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    reserve: Region | Sequence[Region] | None = None,
    width: int = 1,
    gap: int = 2,
    margin: int = 1,
    glazing: Materials = GLAZING,
    shutters: Materials | None = None,
) -> tuple[Region, ...]:
    """One row of framed openings spaced along a face, with bays kept clear for a door.

    `region` is the band the openings sit in: as tall as they are, as long as the run they are
    spaced across, one cell thick on the axis `outward` names, which is the way the face looks.
    `reserve` cuts the band at every bay and centres each stretch on its own, the way a wall with
    a door and an outshot in it is laid out; a door's region grown a cell each side is the usual
    bay. A stretch too short to hold one opening is refused rather than left blank, so grow a bay
    to the wall's end where you want a blank stretch. Each opening is `width` cells across; `gap`
    is the wall between two frames and `margin` the wall kept at each end of a stretch, both
    counted outside the frames, so a jamb never lands on a corner unless `margin=0` asks for it.
    `glazing` and `shutters` go to `framed_opening`, which dresses every opening. Returns the
    glazed holes in the order written, west to east or north to south.
    """
    face = Face.of(region, outward, BadOpening, "a window row")
    _at_least_one("width", width)
    _counted("gap", gap)
    _counted("margin", margin)
    reserved = bays.bays(reserve)
    for bay in reserved:
        bays.in_walls(region, bay, BadOpening)
    low, high = face.span()
    runs = bays.stretches(low, high, face.along, reserved)
    if not runs:
        raise BadOpening(
            f"every cell of a {region.size} band is inside a reserved bay, so there is nowhere "
            f"for a {width} by {region.height} framed opening; narrow a bay or lengthen the band"
        )
    holes: list[Region] = []
    for start, end in runs:
        found = offsets(end - start + 1, width, gap + 2, margin + 1)
        if not found:
            raise BadOpening(_no_opening(face, region, start, end, reserved, width, gap, margin))
        for offset in found:
            first = start + offset
            holes.append(face.box(first, first + width - 1, region.min.y, region.max.y))
    for hole in holes:
        framed_opening(b, hole, materials, outward=outward, glazing=glazing, shutters=shutters)
    return tuple(holes)


def _no_opening(
    face: Face,
    region: Region,
    start: int,
    end: int,
    reserved: tuple[Region, ...],
    width: int,
    gap: int,
    margin: int,
) -> str:
    way_out = (
        "grow the bay to the wall's end to leave the run blank, or narrow the opening, the gap "
        "or the margin"
        if reserved
        else "lengthen the band, or narrow the opening, the gap or the margin"
    )
    return (
        f"the {end - start + 1}-cell run from {face.along} = {start} to {end}"
        f"{bays.beside(face.along, start, end, reserved)} in a {region.size} band holds no "
        f"{width} by {region.height} framed opening with a gap of {gap} and a margin of "
        f"{margin}; {way_out}"
    )


def _shutter(b: BuildContext, at: Cell, leaves: MaterialSet, outward: Direction) -> None:
    state = leaves.pick(b.rng, Role.PRIMARY)
    carried = carries(state.name)
    if OPEN in carried:
        state = state.with_properties(open=OPENED)
    place(b, at, state, facing=outward if FACING in carried else None)


def _shifted(face: Face, region: Region, steps: int) -> Region:
    return Region.corners(face.outside(region.min, steps), face.outside(region.max, steps))


def _thin(outward: Direction) -> str:
    return ACROSS_X if outward in (Direction.EAST, Direction.WEST) else ACROSS_Z


def _at_least_one(name: str, value: int) -> None:
    if value < 1:
        raise BadOpening(f"an opening is at least one cell across, and {name} is {value}")


def _counted(name: str, value: int) -> None:
    if value < 0:
        raise BadOpening(
            f"{name} is a count of wall cells, so it is never below zero, and it is {value}"
        )
