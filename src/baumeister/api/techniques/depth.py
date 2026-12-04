"""Depth and texture: relief standing proud of a wall face or cut back into it, toothed corners
in a second stone, and a stepped base course standing outside the walls.

The early cottage's walls were flat between their corner posts, and the lint that now reads a
depth profile along every side calls any run longer than eight cells at one depth a flat wall.
The three techniques here are the answers a builder has: `wall_relief` breaks a run with bands
that stand proud or panels that step back, `quoins` articulate the corner in a second material the
way a stone building does where a timber one has a post, and `plinth` gives the walls a battered
base to stand on, which the author built out of two boxes and a ring.

`wall_relief` and the openings techniques read a wall through the same `Face`, so the direction
arithmetic lives in one place. Bands are laid out by `offsets`, the arithmetic `window_grid` and
`window_row` use, so a relief and a row of windows on the same wall are centred by the same rule.

A recessed panel keeps the wall closed. Cutting the face back would open the room behind it, so
the cells from the face inward become air and the wall's material is written at the new face,
which costs the room that cell. A one-block wall stays a wall.

Quoins are flush and alternate by course parity from the bottom, the same phase at all four
corners, so the two toothed edges of one wall read as a pair. They overwrite whatever the corner
holds, which is what makes them the stone alternative to a corner post rather than a thing to fit
beside one. Depth at a corner is `pillar`'s and `wall_relief`'s, not theirs.

The plinth stands outside the footprint and never inside it: course `k` from the bottom is a ring
`courses - k` cells wide, one course at a time, which is the author's own ring. The drip is the
`trim` role, drawn only when the set declares one; falling back to the primary would be another
course rather than a drip, so `declared` is the question asked.

A ring with a notch cut out of it for a threshold is not a thing `walls` draws, so the plinth
writes its own, through the ring writer in `bays.py`. That walks the course in the order `walls`
walks it and spends one pick per written cell, so a plinth with no bay reserved lays the same
blocks in the same order from the same generator as it always did; what changes is that its cells
carry the technique's name rather than the primitive's, which is what actually wrote them.

`quoins`, the relief bands and the plinth's rings all write cells no primitive names, so they
write through the raw verbs under the technique's own name, which the decorator has already
pushed. Every refusal is a `BadRelief`, this module's own error.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.openings import offsets
from baumeister.api.region import Direction, Region
from baumeister.api.registration import technique
from baumeister.api.techniques import bays
from baumeister.api.techniques.openings import Face
from baumeister.blueprint import BuildContext
from baumeister.grid import AIR, Cell

QUOIN_CLEARANCE: Final = 2
"""Two quoins on one wall stay apart when the wall is at least `2 * reach + 2` cells long: the
two corners, and `reach` cells beside each."""


class BadRelief(ApiError):
    """A relief, a quoin or a plinth was asked for from a region, a direction or a depth that
    cannot carry it."""


@technique
def wall_relief(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    reserve: Region | Sequence[Region] | None = None,
    outset: int = 1,
    inset: int = 0,
    pitch: int = 4,
    width: int = 1,
    margin: int = 1,
    role: Role = Role.PRIMARY,
) -> Region:
    """Bands standing proud of a wall face, panels cut back between them, along the whole run.

    `region` is the face, one cell thick on the axis `outward` names, which is the way it looks;
    `SHELL.face(Direction.SOUTH)` is the usual way to get one. Bands are `width` cells wide,
    one every `pitch` cells from the start of one to the start of the next, centred on the run
    with at least `margin` cells of wall kept at each end, so with the default margin no band
    lands on a corner. They run the full height of the face; a horizontal string course is a
    `beam`. `outset` is how many cells a band stands proud of the face, `inset` how many cells
    the panels between bands are cut back into it, and both zero is refused because it would be
    no relief at all.

    A recessed panel keeps the wall closed: the cells from the face inward become air and the
    wall is written again `inset` cells in, so a one-block wall stays a wall and the room behind
    gives up that cell. `reserve` keeps a bay clear, because a band or a panel overwrites what is
    in its way: the run is cut at every bay, nothing is written inside one at any course, and a
    stretch too short for one band is refused. Returns the face grown `outset` outward and
    `inset` inward, the box it may have written.
    """
    face = Face.of(region, outward, BadRelief, "a relief")
    _depths(outset, inset)
    _laid_out(pitch, width, margin)
    palette = MaterialSet.of(materials)
    reserved = bays.bays(reserve)
    for bay in reserved:
        bays.in_walls(region, bay, BadRelief)
    low, high = face.span()
    runs = bays.stretches(low, high, face.along, reserved)
    if not runs:
        raise BadRelief(
            f"every position of a {region.size} face is inside a reserved bay, so there is "
            f"nowhere for a band {width} wide; narrow a bay or lengthen the face"
        )
    bands: set[int] = set()
    for start, end in runs:
        found = offsets(end - start + 1, width, pitch - width, margin)
        if not found:
            raise BadRelief(_no_band(face, region, start, end, reserved, width, pitch, margin))
        bands |= {start + first + step for first in found for step in range(width)}
    dressed = {position for start, end in runs for position in range(start, end + 1)}
    for y in range(region.min.y, region.max.y + 1):
        for position in sorted(dressed):
            cell = face.at(position, y)
            if position in bands:
                for step in range(1, outset + 1):
                    b.set_block(*face.outside(cell, step), palette.pick(b.rng, role))
            elif inset:
                for step in range(inset):
                    b.set_block(*face.inside(cell, step), AIR)
                b.set_block(*face.inside(cell, inset), palette.pick(b.rng, role))
    return Region.corners(
        face.inside(face.at(low, region.min.y), inset),
        face.outside(face.at(high, region.max.y), outset),
    )


def _no_band(
    face: Face,
    region: Region,
    start: int,
    end: int,
    reserved: tuple[Region, ...],
    width: int,
    pitch: int,
    margin: int,
) -> str:
    way_out = (
        "grow the bay to the face's end to leave the run blank, or narrow the band, the pitch "
        "or the margin"
        if reserved
        else "lengthen the face, or narrow the band, the pitch or the margin"
    )
    return (
        f"the {end - start + 1}-cell run from {face.along} = {start} to {end}"
        f"{bays.beside(face.along, start, end, reserved)} in a {region.size} face holds no band "
        f"{width} wide at a pitch of {pitch} with a margin of {margin}; {way_out}"
    )


@technique
def quoins(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    reach: int = 1,
    reserve: Region | Sequence[Region] | None = None,
    role: Role = Role.PRIMARY,
) -> Region:
    """Alternating corner blocks up all four uprights of the walls `region` names.

    At every course of every corner the corner cell and `reach` cells beside it are written from
    `materials`, reaching along one wall on the bottom course, along the other on the next, and
    so on up, the same way round at all four corners, so each corner reads as toothed from both
    faces it meets. Flush with the wall and nothing outside the region: a quoin articulates the
    corner in a second stone, which is the stone building's alternative to a timber corner post,
    and it overwrites whatever the corner holds. `reserve` keeps a bay clear: a quoin cell inside
    one is not written and the teeth carry on above and below it, which is how a corner is
    articulated past an opening that reaches it. A region too narrow for the two quoins on one
    wall to stay apart is refused. Returns the region.
    """
    if reach < 1:
        raise BadRelief(f"a quoin reaches at least one cell along the wall, and reach is {reach}")
    needed = 2 * reach + QUOIN_CLEARANCE
    if region.width < needed or region.length < needed:
        raise BadRelief(
            f"quoins reaching {reach} need a wall at least {needed} cells long so the two on it "
            f"stay apart, and this region is {region.width} by {region.length} on the ground; "
            f"widen the region or shorten the reach"
        )
    palette = MaterialSet.of(materials)
    reserved = bays.bays(reserve)
    for bay in reserved:
        bays.in_walls(region, bay, BadRelief)
    for course, y in enumerate(range(region.min.y, region.max.y + 1)):
        for upright in region.corners_at():
            corner = Cell(upright.min.x, y, upright.min.z)
            for cell in _quoin(region, corner, reach, along_x=course % 2 == 0):
                if any(cell in bay for bay in reserved):
                    continue
                b.set_block(cell.x, cell.y, cell.z, palette.pick(b.rng, role))
    return region


@technique
def plinth(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    courses: int = 1,
    reserve: Region | Sequence[Region] | None = None,
) -> Region:
    """A battered base standing outside the walls `region` names, stepping in as it rises.

    `courses` is how many of the walls' bottom courses the plinth stands against: the lowest is a
    ring `courses` cells wide outside the footprint, the next one cell narrower, and so on, so
    the batter is one cell per course. Each ring is drawn from `primary`. When the set declares a
    `trim` role, a drip one cell wide and one course tall is laid on top of the top step against
    the wall, from that role; a set with no trim gets no drip, because a fallback to the wall
    block would be another course rather than a drip. `reserve` is the bays to keep clear, a
    door's region grown a cell each side being the usual one: every ring and the drip stop at the
    ground in front of a bay and start again past it, so the threshold is open and nothing has to
    be cut back afterwards. Nothing inside the footprint is touched, and `courses` past the
    region's height is refused. Returns the box from the base ring's outer corner up to the drip,
    or to the top step when there is none.
    """
    if courses < 1:
        raise BadRelief(f"a plinth is at least one course tall, and courses is {courses}")
    if courses > region.height:
        raise BadRelief(
            f"a plinth stands against the walls' bottom courses, and {courses} courses is more "
            f"than the {region.height} this region has"
        )
    palette = MaterialSet.of(materials)
    reserved = bays.bays(reserve)
    for bay in reserved:
        bays.in_walls(region, bay, BadRelief)
    shadowed = bays.shadow(region, reserved, courses)
    for step in range(courses):
        wide = courses - step
        bays.ring(b, region, wide, region.min.y + step, palette, Role.PRIMARY, shadowed)
    top = region.min.y + courses - 1
    if palette.declared(Role.TRIM):
        top += 1
        bays.ring(b, region, 1, top, palette, Role.TRIM, shadowed)
    return Region.corners(
        (region.min.x - courses, region.min.y, region.min.z - courses),
        (region.max.x + courses, top, region.max.z + courses),
    )


def _quoin(region: Region, corner: Cell, reach: int, *, along_x: bool) -> list[Cell]:
    toward_x = 1 if corner.x == region.min.x else -1
    toward_z = 1 if corner.z == region.min.z else -1
    beside = [
        Cell(corner.x + toward_x * step, corner.y, corner.z)
        if along_x
        else Cell(corner.x, corner.y, corner.z + toward_z * step)
        for step in range(1, reach + 1)
    ]
    return [corner, *beside]


def _depths(outset: int, inset: int) -> None:
    for name, value in (("outset", outset), ("inset", inset)):
        if value < 0:
            raise BadRelief(
                f"{name} is a count of cells, so it is never below zero, and it is {value}"
            )
    if outset == 0 and inset == 0:
        raise BadRelief(
            "outset and inset are both zero, which is no relief; give the bands an outset to "
            "stand proud, the panels an inset to step back, or both"
        )


def _laid_out(pitch: int, width: int, margin: int) -> None:
    if width < 1:
        raise BadRelief(f"a band is at least one cell wide, and width is {width}")
    if pitch <= width:
        raise BadRelief(
            f"pitch is the distance from the start of one band to the start of the next, so it "
            f"is more than the band's width, and pitch is {pitch} against a width of {width}"
        )
    if margin < 0:
        raise BadRelief(
            f"margin is a count of wall cells, so it is never below zero, and it is {margin}"
        )
