"""What goes through a wall, and which of its states the primitive owns.

`docs/04-building-api.md` draws the line these three sit on: a primitive sets its own orientation
and half states, and the finalizer computes connection and corner states afterward (P1 D7). So
`door` writes `facing`, `half` and `open` and never `hinge`, and `window` and `window_grid` write
no orientation at all, because glazing is panes, glass and bars, families with no `facing` to
write (DP15). An author who wants a trapdoor or a stair as glazing writes the orientation into
the block string, which `MaterialSet` already parses.

`BadOpening` lives here rather than in `api/errors.py` (DP13). Three branches build this package
in the same week, and a shared error module is the one file all three would append to at the same
last line.
"""

from __future__ import annotations

from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.orientation import oriented
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import primitive
from baumeister.blueprint import BuildContext
from baumeister.grid import AIR, Cell

GLAZING: Final = "glass_pane"
DOOR: Final = "oak_door"
LOWER: Final = "lower"
UPPER: Final = "upper"
OPENED: Final = "true"
ACROSS_X: Final = "x"
ACROSS_Z: Final = "z"
AXIS: Final = "axis"
UPRIGHT: Final = "y"
REACH: Final = 1
"""How far a jamb stands from the hole in the wall plane, and a lintel above it, in cells."""


class BadOpening(ApiError):
    """An opening was asked for from a region or a direction that cannot hold one."""


@primitive
def window(b: BuildContext, region: Region, glazing: Materials = GLAZING) -> Region:
    """Glazes every cell of `region`, one draw per cell, and hands the region back.

    `glazing` is what the opening is filled with, a block or a material set like any other, and
    it defaults to `glass_pane`. A pane, a glass block, iron bars, a trapdoor or a stair all work;
    a family with a `facing=` of its own is written with that state in the block string, because
    a window sets no orientation.

    Thin on purpose. Its job is to be the named opening, so a window reads as a window wherever
    the build is counted, and so that `window_grid` has something to compose.
    """
    materials = MaterialSet.of(glazing)
    for cell in region.cells():
        b.set_block(cell.x, cell.y, cell.z, materials.pick(b.rng, Role.PRIMARY))
    return region


@primitive
def window_grid(
    b: BuildContext,
    region: Region,
    glazing: Materials = GLAZING,
    *,
    width: int = 1,
    height: int = 2,
    gap: int = 2,
    margin: int = 1,
) -> tuple[Region, ...]:
    """Spaces openings across and up a wall face, and returns them in the order written.

    `region` is the face to glaze and is one cell thick on x or z, because a window grid sits in
    a wall; `SHELL.face(Direction.WEST)` is the usual way to get one. `glazing` is what each
    opening is filled with, as `window` takes it. Each opening is `width` cells across and
    `height` cells up, neighbours are `gap` cells of wall apart, and at least `margin` cells of
    wall are kept at every edge of the face. All four are block counts. Whatever is left over is
    split between the two ends, the odd cell going to the far one, so the openings read as
    centred.

    A face that cannot hold one opening is refused rather than left blank: a grid that silently
    places nothing is a blank wall nobody notices until the render.
    """
    _positive("width", width)
    _positive("height", height)
    _counted("gap", gap)
    _counted("margin", margin)
    across = _across(region)
    columns = offsets(region.width if across == ACROSS_X else region.length, width, gap, margin)
    rows = offsets(region.height, height, gap, margin)
    if not columns or not rows:
        raise BadOpening(
            f"a {region.size} face holds no {width} by {height} opening with a gap of {gap} and "
            f"a margin of {margin}; widen the face, or narrow the opening, the gap or the margin"
        )
    return tuple(
        window(b, _opening(region, across, column, width, row, height), glazing)
        for row in rows
        for column in columns
    )


@primitive
def door(
    b: BuildContext,
    at: tuple[int, int, int],
    facing: Direction,
    material: Materials = DOOR,
    *,
    opened: bool = False,
) -> Region:
    """A two-block door with its lower half at `at`, both halves drawn once and matched.

    `at` is the `(x, y, z)` of the lower half, a cell rather than a region because a door is a
    position in a wall rather than a volume an author lays out; the cell above it is written too,
    and the two cells come back as the returned region, so a door still chains. `facing` is one
    of the four horizontal directions and is the way the door opens toward, so a door in a south
    wall that opens into the garden faces south. `opened` writes the door standing open, which is
    a look rather than a state the game will change.

    One draw serves both halves, because two different blocks stacked would be half a door and is
    refused when the build is finalized. The hinge is left unwritten: which side a door hinges on
    depends on its neighbours, and that is computed for you.
    """
    if facing not in HORIZONTAL:
        raise BadOpening(
            f"a door faces one of the four walls, and {facing} is not one of "
            f"{', '.join(HORIZONTAL)}; a door's facing is the way it opens toward"
        )
    state = MaterialSet.of(material).pick(b.rng, Role.PRIMARY)
    written = {"facing": str(facing)} | ({"open": OPENED} if opened else {})
    x, y, z = at
    b.set_block(x, y, z, state.with_properties(half=LOWER, **written))
    b.set_block(x, y + 1, z, state.with_properties(half=UPPER, **written))
    return Region.corners(at, (x, y + 1, z))


@primitive
def doorway(
    b: BuildContext,
    region: Region,
    materials: Materials | None = None,
    *,
    jambs: bool = True,
    lintel: bool = True,
) -> Region:
    """Cuts the hole `region` names clean through a wall, and dresses it if given something to.

    `region` is the hole and every cell of it is carved to air, so a doorway works on a wall that
    is already built. There is no `outward` here, because a doorway has no outside: the wall runs
    along whichever horizontal axis the hole is longer on, and a hole one cell across both ways,
    which is what a plain door-sized opening is, is read off the blocks standing beside it. A
    region thick on both x and z is refused.

    With `materials` it is dressed: a jamb one cell each side of the hole at every course of it
    and a lintel one course over the hole and both jambs, both from `primary`. `jambs=False` and
    `lintel=False` switch each off. Orientation is written where the block carries it, so a log
    jamb stands upright and a log lintel lays its grain along the opening.

    **It never lays a sill**, which is the whole point of it: a slab standing in the floor is
    right under a window and at a front door and wrong in the middle of a room. Reach for
    `framed_opening` when the opening wants glazing, shutters or a threshold step.

    Returns the hole when it is only a hole, and the box out to the jambs and up to the lintel
    when it is dressed: everything the call may have written either way.
    """
    across = _run(b, region)
    for cell in region.cells():
        b.set_block(cell.x, cell.y, cell.z, AIR)
    if materials is None:
        return region
    frame = MaterialSet.of(materials)
    upright = oriented(frame, Role.PRIMARY, AXIS, UPRIGHT)
    along = oriented(frame, Role.PRIMARY, AXIS, across)
    low, high = _jamb_planes(region, across)
    if jambs:
        for plane in (low, high):
            for cell in plane.cells():
                b.set_block(cell.x, cell.y, cell.z, upright.pick(b.rng, Role.PRIMARY))
    if lintel:
        for cell in _lintel_course(low, high).cells():
            b.set_block(cell.x, cell.y, cell.z, along.pick(b.rng, Role.PRIMARY))
    return Region.corners(low.min, Cell(high.max.x, high.max.y + REACH, high.max.z))


def _run(b: BuildContext, region: Region) -> str:
    """The axis the wall the hole is cut in runs along.

    The region answers whenever it is longer on one horizontal axis than the other. A plain
    door-sized hole is one cell across both ways and cannot, so the wall says instead: the axis
    with more placed cells beside the hole is the one the wall runs along, and x breaks a tie.
    Getting this wrong stands the jambs in the rooms either side instead of in the wall.
    """
    if region.width > 1 or region.length > 1:
        return _across(region, "a doorway", "cut one wall at a time")
    beside = {
        axis: sum(
            _placed(b, cell, step, 0) if axis == ACROSS_X else _placed(b, cell, 0, step)
            for cell in region.cells()
            for step in (-REACH, REACH)
        )
        for axis in (ACROSS_X, ACROSS_Z)
    }
    return ACROSS_Z if beside[ACROSS_Z] > beside[ACROSS_X] else ACROSS_X


def _placed(b: BuildContext, cell: Cell, dx: int, dz: int) -> bool:
    return b.get_block(cell.x + dx, cell.y, cell.z + dz).name != AIR.name


def _jamb_planes(region: Region, across: str) -> tuple[Region, Region]:
    """The two one-cell columns beside the hole, at every course of it."""
    if across == ACROSS_X:
        near = Region.corners(
            (region.min.x - REACH, region.min.y, region.min.z),
            (region.min.x - REACH, region.max.y, region.max.z),
        )
        far = Region.corners(
            (region.max.x + REACH, region.min.y, region.min.z),
            (region.max.x + REACH, region.max.y, region.max.z),
        )
        return near, far
    near = Region.corners(
        (region.min.x, region.min.y, region.min.z - REACH),
        (region.max.x, region.max.y, region.min.z - REACH),
    )
    far = Region.corners(
        (region.min.x, region.min.y, region.max.z + REACH),
        (region.max.x, region.max.y, region.max.z + REACH),
    )
    return near, far


def _lintel_course(low: Region, high: Region) -> Region:
    """The course over the hole and both jambs, one cell thick in the wall plane."""
    return Region.corners(
        Cell(low.min.x, low.max.y + REACH, low.min.z),
        Cell(high.max.x, high.max.y + REACH, high.max.z),
    )


def _across(
    region: Region, what: str = "a window grid", fix: str = "glaze one face at a time"
) -> str:
    """The horizontal axis the openings march along: the longer one, and x when both are one."""
    if region.width > 1 and region.length > 1:
        raise BadOpening(
            f"{what} sits in a wall, so its region is one cell thick on x or z, and "
            f"{region.size} is {region.width} by {region.length} across; {fix}"
        )
    return ACROSS_X if region.width >= region.length else ACROSS_Z


def offsets(size: int, opening: int, gap: int, margin: int) -> tuple[int, ...]:
    """Where each opening starts on one axis, counted from the region's own minimum corner."""
    usable = size - 2 * margin
    if usable < opening:
        return ()
    count = (usable + gap) // (opening + gap)
    leftover = usable - (count * opening + (count - 1) * gap)
    first = margin + leftover // 2
    return tuple(first + index * (opening + gap) for index in range(count))


def _opening(region: Region, across: str, column: int, width: int, row: int, height: int) -> Region:
    low_y = region.min.y + row
    high_y = low_y + height - 1
    if across == ACROSS_X:
        low_x = region.min.x + column
        return Region.corners(
            (low_x, low_y, region.min.z), (low_x + width - 1, high_y, region.max.z)
        )
    low_z = region.min.z + column
    return Region.corners((region.min.x, low_y, low_z), (region.max.x, high_y, low_z + width - 1))


def _positive(name: str, value: int) -> None:
    if value < 1:
        raise BadOpening(f"an opening is at least one cell on every axis, and {name} is {value}")


def _counted(name: str, value: int) -> None:
    if value < 0:
        raise BadOpening(
            f"{name} is a count of wall cells, so it is never below zero, and it is {value}"
        )
