"""Ground: the something a building stands on, laid tight, because it competes with the building
for pixels.

Every picture of a build is drawn at one scale, 1024 over the longest side of everything placed,
terrain included. The early cottage's author laid a 23 by 19 pad two courses deep and spent 874
of the build's 2,344 blocks on dirt nobody can see, and every picture of the cottage paid for
them: the shutters, the sills and the moss were drawn at less than half the pixels per block the
probes had. The author's own note for the next build was a tighter pad, one course of subsoil,
and coarse dirt at one in twenty. `apron` is that note as a call, with the tight footprint as its
default and the reason in its docstring.

An apron is three things in one call: turf as a ring around the footprint, never inside it,
because the inside is the building's own floor; subsoil under the turf and under the footprint,
so the building stands on ground and nothing floats; and a worn path from one face of the
building to the apron's edge. The subsoil goes through `box`. The turf and the path are written
here, cell by cell through the writers in `bays.py`, because a ring or a path with the ground in
front of a threshold left out of it is not a thing `walls` or `floor` draws; those writers walk
and draw exactly as the two primitives do, so an apron with no bay reserved is the apron it
always was. Every cell is labelled and nothing here is a raw placement. Every refusal is a
`BadApron`, this module's own error.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.massing import box
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import technique
from baumeister.api.techniques import bays
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell

DEFAULT_MARGIN: Final = 2
"""Two cells of turf reads as ground, and every cell past that is detail taken from every view."""
DEFAULT_DEPTH: Final = 1
DEFAULT_PATH_WIDTH: Final = 3


class BadApron(ApiError):
    """An apron was asked for with a margin, a depth or a path that cannot be laid."""


@technique
def apron(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    margin: int = DEFAULT_MARGIN,
    depth: int = DEFAULT_DEPTH,
    path: Direction | None = None,
    path_width: int = DEFAULT_PATH_WIDTH,
    reserve: Region | Sequence[Region] | None = None,
) -> Region:
    """Turf, subsoil and a worn path around a building, in one call and kept tight.

    `region` is the footprint the building stands on, with its bottom course at grade, the turf
    course; the walls' region is the usual thing to hand it. The turf is a ring `margin` cells
    wide outside the footprint at that course, from `primary`, and never enters the footprint,
    which is the building's own floor. The subsoil is `depth` courses under the turf and under
    the footprint, from `secondary`, so the building stands on ground and nothing floats.
    `path` names the face the path leaves from, one of the four walls, and the path runs from
    that face to the apron's edge, `path_width` cells wide centred on the face, from `trim` on
    the turf course. Declare a `trim`, or the path is drawn in the turf block and invisible.
    `reserve` keeps the turf and the path off the ground in front of a bay, for a threshold
    stone or a floor of your own; the subsoil is laid under it regardless, so nothing floats. A
    path with no margin to cross or wider than its face is refused. Returns the box from the
    subsoil's bottom to the turf course over the whole apron.

    Two cells is the default because pixels are the budget: a picture is drawn at one scale over
    everything placed, terrain included, so ground past what reads as ground costs detail in
    every view.
    """
    if margin < 0:
        raise BadApron(
            f"margin is how many cells of turf lie outside the footprint, so it is never below "
            f"zero, and it is {margin}; 0 is subsoil alone"
        )
    if depth < 0:
        raise BadApron(
            f"depth is how many courses of subsoil lie under the apron, so it is never below "
            f"zero, and it is {depth}; 0 is turf alone"
        )
    if path_width < 1:
        raise BadApron(f"a path is at least one cell wide, and path_width is {path_width}")
    if path is not None and path not in HORIZONTAL:
        raise BadApron(
            f"a path leaves from one of the four walls, and path is {path}; it is one of "
            f"{', '.join(HORIZONTAL)}"
        )
    if path is not None and margin == 0:
        raise BadApron(
            "a path runs from the building's face to the apron's edge, and with margin 0 there "
            "is no apron for it to cross; give the apron a margin or leave the path out"
        )
    footprint = region.face(Direction.DOWN)
    grade = region.min.y
    outer = footprint.outset(margin, y=0)
    strip = None if path is None else _strip(footprint, outer, path, path_width)
    palette = MaterialSet.of(materials)
    reserved = bays.bays(reserve)
    for bay in reserved:
        bays.in_walls(footprint, bay, BadApron)
    shadowed = bays.shadow(footprint, reserved, margin)
    if depth > 0:
        subsoil = Region.corners(
            (outer.min.x, grade - depth, outer.min.z), (outer.max.x, grade - 1, outer.max.z)
        )
        box(b, subsoil, palette, role=Role.SECONDARY)
    if margin > 0:
        bays.ring(b, footprint, margin, grade, palette, Role.PRIMARY, shadowed)
    if strip is not None:
        bays.course(b, strip, palette, Role.TRIM, shadowed)
    return Region.corners((outer.min.x, grade - depth, outer.min.z), outer.max)


def _strip(footprint: Region, outer: Region, path: Direction, width: int) -> Region:
    """The path's cells: from one cell outside the footprint's face to the apron's edge, `width`
    cells centred on the face, an even face rounding toward its low end."""
    across = footprint.width if path in (Direction.NORTH, Direction.SOUTH) else footprint.length
    if width > across:
        raise BadApron(
            f"a path {width} wide is wider than the {across}-cell face it leaves from; narrow "
            f"the path or widen the building"
        )
    low = footprint.min.x if path in (Direction.NORTH, Direction.SOUTH) else footprint.min.z
    first = low + (across - width) // 2
    last = first + width - 1
    y = footprint.min.y
    if path is Direction.SOUTH:
        return Region.corners(Cell(first, y, footprint.max.z + 1), Cell(last, y, outer.max.z))
    if path is Direction.NORTH:
        return Region.corners(Cell(first, y, outer.min.z), Cell(last, y, footprint.min.z - 1))
    if path is Direction.EAST:
        return Region.corners(Cell(footprint.max.x + 1, y, first), Cell(outer.max.x, y, last))
    return Region.corners(Cell(outer.min.x, y, first), Cell(footprint.min.x - 1, y, last))
