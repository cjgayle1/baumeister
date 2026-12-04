"""The four roof families, one course loop, and every corner left to the finalizer.

A roof is a stack of courses. A course is a band `pitch` cells tall whose topmost cell is a stair
from the `primary` role pointing at the ridge and whose cells below it, when the pitch is steeper
than one, are solid blocks from `secondary`. A gable steps in from the two edges perpendicular to
its ridge, a hip from all four, a shed from one, and a flat roof is a single course over the whole
footprint. That shared shape is what makes four families one file.

`facing` on a stair names the side its full-height part is on, so a slope that falls to the north
carries `facing=south`: the stair points uphill, at the ridge. Read as a picture rather than as a
property, that is the same statement as every course stepping down and outward.

No roof writes `shape`. A hip's corner is two stairs of different facings meeting, and vanilla's
`getStairsShape` turns that pair into `outer_left` or `outer_right`; computing it here would be a
second implementation of a rule the paste lane already proves against the game (P1 D7), and it
would be the implementation nobody checks.

Materials use the roles D7 fixed. `primary` is the sloping skin, `secondary` is the solid block
behind a stair when the pitch is steeper than one, `trim` is the ridge. So a bare block string is
a complete answer for the commonest roof there is, a 45 degree gable over an even span, because
that roof is a pure stair skin with no ridge cell and no fill.

`Ridge` and `BadRoof` live here rather than in `api/region.py` and `api/errors.py` (DP13, DP14):
both of those are files another branch is writing in this week, and a mechanical merge is worth
more than a tidy module.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, NamedTuple

from baumeister.api.errors import ApiError
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import primitive
from baumeister.blueprint import BuildContext
from baumeister.grid import Cell

AXIS_X: Final = "x"
AXIS_Z: Final = "z"
BOTTOM: Final = "bottom"
MIN_SPAN: Final = 2
HIP_STEP: Final = 3

Column = tuple[int, int]


class Ridge(StrEnum):
    """Which way a gable or hip roof's ridge line runs, and so which way its slopes fall."""

    EAST_WEST = "east_west"
    NORTH_SOUTH = "north_south"


class BadRoof(ApiError):
    """A roof was asked for from a footprint, a pitch or an overhang that cannot make one."""


@dataclass(frozen=True)
class Course:
    """One column of the skin: where its top cell sits, which way it points, how deep it runs.

    `facing` is None for a cap, the one line a gable or a hip finishes with, which is written as a
    plain state with no orientation: whatever block its role answers, because there is no slope
    left for a facing to name. A set that declares the role gives a solid block; a bare stairs
    string falls back to its primary and caps in stairs.
    """

    top: int
    facing: Direction | None
    depth: int
    role: Role


Skin = Mapping[Column, Course]


class RoofParts(NamedTuple):
    """One roof worked out and not yet written: where it sits, where it starts, what its skin
    does, and which axis its end walls stand on.

    The one arithmetic a roof has, read twice: the primitive writes from it and `RoofPlan`
    answers from it, so what a plan says and what a build does cannot come apart.
    """

    ground: Region
    base: int
    skin: Skin
    along: str | None
    """The axis the two end walls sit on, and None for a family that has none."""


def _gable_parts(region: Region, pitch: int, overhang: int, ridge: Ridge | None) -> RoofParts:
    _pitched(pitch)
    ground = _footprint(region, overhang)
    line = _longer(region) if ridge is None else ridge
    slope = AXIS_Z if line is Ridge.EAST_WEST else AXIS_X
    _spanned(ground, slope)
    base = region.max.y + 1
    return RoofParts(ground, base, _gable_skin(ground, base, pitch, slope), _other(slope))


def _hip_parts(region: Region, pitch: int, overhang: int) -> RoofParts:
    _pitched(pitch)
    ground = _footprint(region, overhang)
    _spanned(ground, AXIS_X)
    _spanned(ground, AXIS_Z)
    base = region.max.y + 1
    return RoofParts(ground, base, _hip_skin(ground, base, pitch), None)


def _shed_parts(region: Region, fall: Direction, pitch: int, overhang: int) -> RoofParts:
    _pitched(pitch)
    if fall not in HORIZONTAL:
        raise BadRoof(
            f"a shed roof falls toward one of the four walls, and {fall} is not one of "
            f"{', '.join(HORIZONTAL)}; a roof that fell up or down would have no slope"
        )
    ground = _footprint(region, overhang)
    slope = AXIS_Z if fall in (Direction.NORTH, Direction.SOUTH) else AXIS_X
    _spanned(ground, slope)
    base = region.max.y + 1
    return RoofParts(ground, base, _shed_skin(ground, base, pitch, fall, slope), _other(slope))


def _flat_parts(region: Region, overhang: int) -> RoofParts:
    ground = _footprint(region, overhang)
    base = region.max.y + 1
    skin = {
        (x, z): Course(base, None, 1, Role.PRIMARY)
        for x in range(ground.min.x, ground.max.x + 1)
        for z in range(ground.min.z, ground.max.z + 1)
    }
    return RoofParts(ground, base, skin, None)


@dataclass(frozen=True)
class RoofPlan:
    """Where a roof's cells land, worked out without building it.

    Same arithmetic the roof primitives use, so a plan and the roof it describes cannot
    disagree, and a plan refuses exactly what the build would have refused. Ask it before you
    build, to know the course a dormer face starts at or the height a chimney has to clear, and
    after, to check what you got.

    Build one with the constructor that matches the roof: `RoofPlan.gable(walls)` takes what
    `gable_roof(b, walls, ...)` takes, less the context and the materials, and so on for the
    other three.
    """

    _parts: RoofParts

    @classmethod
    def gable(
        cls, region: Region, *, pitch: int = 1, overhang: int = 1, ridge: Ridge | None = None
    ) -> RoofPlan:
        """What `gable_roof` would build over the walls `region` names."""
        return cls(_gable_parts(region, pitch, overhang, ridge))

    @classmethod
    def hip(cls, region: Region, *, pitch: int = 1, overhang: int = 1) -> RoofPlan:
        """What `hip_roof` would build over the walls `region` names."""
        return cls(_hip_parts(region, pitch, overhang))

    @classmethod
    def shed(
        cls,
        region: Region,
        *,
        fall: Direction = Direction.SOUTH,
        pitch: int = 1,
        overhang: int = 1,
    ) -> RoofPlan:
        """What `shed_roof` would build over the walls `region` names."""
        return cls(_shed_parts(region, fall, pitch, overhang))

    @classmethod
    def flat(cls, region: Region, *, overhang: int = 1) -> RoofPlan:
        """What `flat_roof` would build over the walls `region` names."""
        return cls(_flat_parts(region, overhang))

    @property
    def region(self) -> Region:
        """The box the roof fills, which is the region the roof primitive hands back."""
        return _extent(self._parts.ground, self._parts.base, self._parts.skin)

    @property
    def eave_y(self) -> int:
        """The lowest course the skin tops out at."""
        return min(course.top for course in self._parts.skin.values())

    @property
    def ridge_y(self) -> int:
        """The highest course the skin tops out at: the ridge of a gable, the peak of a hip, the
        high edge of a shed, the one course of a flat roof."""
        return max(course.top for course in self._parts.skin.values())

    def skin_y(self, x: int, z: int) -> int | None:
        """The course the skin tops out at in that column, or None where the roof does not
        reach. A dormer face starts one above it, and a chimney has to clear it."""
        course = self._parts.skin.get((x, z))
        return None if course is None else course.top


@primitive
def gable_roof(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    pitch: int = 1,
    overhang: int = 1,
    ridge: Ridge | None = None,
    ends: Materials | None = None,
) -> Region:
    """Two slopes falling from one ridge line, over the walls `region` names.

    `pitch` is whole blocks of rise per block of run: 1 is 45 degrees, 2 is twice as steep, and
    below 1 is refused because a roof rises. `overhang` is how many cells the eave hangs outside
    the walls on every side, 0 for none. The eave lands one cell above the wall top, so an author
    passes the walls and the roof hangs free.

    `ridge` left out means the ridge runs along the longer wall, which is what a builder does;
    the span is then the short one. A span with an odd number of cells gets a ridge line from the
    `trim` role, an even one has its two top courses meet. Declare `trim` as a full block or a
    slab: a ridge drawn from a stair set is written with no facing.

    `ends` fills the two triangular end walls under the skin, flush with the wall below and in
    whatever it names. It is a parameter rather than a default because a real gable end is built
    from the wall's material, not the roof's, so filling it with the roof block would make every
    bare-string gable read wrong.

    `RoofPlan.gable` takes the same arguments and answers where the eave, the ridge and the skin
    land without building anything, so a dormer or a chimney can be placed against the numbers.
    """
    return _built(b, _gable_parts(region, pitch, overhang, ridge), materials, region, ends)


@primitive
def hip_roof(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    pitch: int = 1,
    overhang: int = 1,
) -> Region:
    """Four slopes falling from a ridge, over the walls `region` names.

    `pitch` is whole blocks of rise per block of run, 1 being 45 degrees, and `overhang` is how
    many cells the eave hangs outside the walls on every side. Both read as they do on a gable.

    Each course is the perimeter ring of the footprint stepped in one cell on both horizontal
    axes, so the roof closes itself on all four sides and there is no end wall to fill. The last
    ring leaves either a line, which is capped from the `trim` role, or two rows meeting. The
    corners are two facings meeting, and the shape each pair makes is computed for you.

    `RoofPlan.hip` takes the same arguments and answers where the eave, the peak and the skin
    land without building anything.
    """
    return _built(b, _hip_parts(region, pitch, overhang), materials, region, None)


@primitive
def shed_roof(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    fall: Direction = Direction.SOUTH,
    pitch: int = 1,
    overhang: int = 1,
    ends: Materials | None = None,
) -> Region:
    """One slope falling the way `fall` points, over the walls `region` names.

    `fall` is the horizontal direction the roof runs downhill toward, so the low eave is on that
    side and the high edge on the other. `pitch` and `overhang` read as they do on a gable.

    Every course is the full run across the slope, so the roof rises a whole span from eave to
    high edge. At a pitch of one that is 45 degrees, which is steep for a shed; a shallower fall
    needs a second parameter and a second geometry and is not in this vocabulary yet.

    `ends` fills the two side walls under the slope, as a gable's does.

    `RoofPlan.shed` takes the same arguments and answers where the eave, the high edge and the
    skin land without building anything.
    """
    return _built(b, _shed_parts(region, fall, pitch, overhang), materials, region, ends)


@primitive
def flat_roof(
    b: BuildContext, region: Region, materials: Materials, *, overhang: int = 1
) -> Region:
    """One course of the `primary` role over the whole footprint, one cell above the wall top.

    `overhang` is how many cells the slab hangs outside the walls on every side, 0 for a roof
    flush with them.

    There is no `pitch` here: a flat roof has one course and no rise, so the parameter would have
    exactly one legal value. A roof with a pitch is one of the other three. A parapet or a fascia
    is a technique, not a parameter here.

    `RoofPlan.flat` takes the same arguments and answers where the one course lands without
    building anything.
    """
    return _built(b, _flat_parts(region, overhang), materials, region, None)


def _built(
    b: BuildContext,
    parts: RoofParts,
    materials: Materials,
    region: Region,
    ends: Materials | None,
) -> Region:
    """The write every roof family shares: the skin, the end walls if it has them and was given
    something to build them of, and the box it all fills."""
    _write(b, MaterialSet.of(materials), parts.skin)
    if ends is not None and parts.along is not None:
        _write_ends(b, MaterialSet.of(ends), parts.skin, region, parts.base, parts.along)
    return _extent(parts.ground, parts.base, parts.skin)


def _gable_skin(footprint: Region, base: int, pitch: int, slope: str) -> dict[Column, Course]:
    low, high = _range(footprint, slope)
    run_low, run_high = _range(footprint, _other(slope))
    span = high - low + 1
    half = span // 2
    uphill_from_low, uphill_from_high = _facings(slope)
    skin: dict[Column, Course] = {}
    for index in range(half):
        top = base + index * pitch + pitch - 1
        for other in range(run_low, run_high + 1):
            skin[_column(slope, low + index, other)] = Course(
                top, uphill_from_low, pitch, Role.PRIMARY
            )
            skin[_column(slope, high - index, other)] = Course(
                top, uphill_from_high, pitch, Role.PRIMARY
            )
    if span % 2:
        for other in range(run_low, run_high + 1):
            skin[_column(slope, low + half, other)] = Course(
                base + half * pitch, None, 1, Role.TRIM
            )
    return skin


def _shed_skin(
    footprint: Region, base: int, pitch: int, fall: Direction, slope: str
) -> dict[Column, Course]:
    low, high = _range(footprint, slope)
    run_low, run_high = _range(footprint, _other(slope))
    downhill = fall in (Direction.SOUTH, Direction.EAST)
    skin: dict[Column, Course] = {}
    for index in range(high - low + 1):
        position = high - index if downhill else low + index
        top = base + index * pitch + pitch - 1
        for other in range(run_low, run_high + 1):
            skin[_column(slope, position, other)] = Course(top, fall.opposite, pitch, Role.PRIMARY)
    return skin


def _hip_skin(footprint: Region, base: int, pitch: int) -> dict[Column, Course]:
    skin: dict[Column, Course] = {}
    index = 0
    while True:
        low_x, high_x = footprint.min.x + index, footprint.max.x - index
        low_z, high_z = footprint.min.z + index, footprint.max.z - index
        smallest = min(high_x - low_x + 1, high_z - low_z + 1)
        if smallest == 1:
            for x in range(low_x, high_x + 1):
                for z in range(low_z, high_z + 1):
                    skin[(x, z)] = Course(base + index * pitch, None, 1, Role.TRIM)
            return skin
        top = base + index * pitch + pitch - 1
        for x in range(low_x, high_x + 1):
            skin[(x, low_z)] = Course(top, Direction.SOUTH, pitch, Role.PRIMARY)
            skin[(x, high_z)] = Course(top, Direction.NORTH, pitch, Role.PRIMARY)
        for z in range(low_z + 1, high_z):
            skin[(low_x, z)] = Course(top, Direction.EAST, pitch, Role.PRIMARY)
            skin[(high_x, z)] = Course(top, Direction.WEST, pitch, Role.PRIMARY)
        if smallest < HIP_STEP:
            return skin
        index += 1


def _write(b: BuildContext, materials: MaterialSet, skin: Skin) -> None:
    for cell, role, properties in sorted(_cells(skin), key=_written_order):
        state = materials.pick(b.rng, role)
        b.set_block(cell.x, cell.y, cell.z, state.with_properties(**properties))


def _write_ends(
    b: BuildContext,
    materials: MaterialSet,
    skin: Skin,
    region: Region,
    base: int,
    along: str,
) -> None:
    """The triangles under the skin at the two ends of the ridge, flush with the wall below.

    The planes are the region's own ends rather than the footprint's, so the end wall sits over
    the wall it belongs to and the roof overhangs past it, which is what a gable does.
    """
    for cell in sorted(_end_cells(skin, region, base, along), key=_cell_order):
        b.set_block(cell.x, cell.y, cell.z, materials.pick(b.rng, Role.PRIMARY))


def _end_cells(skin: Skin, region: Region, base: int, along: str) -> list[Cell]:
    low, high = _range(region, along)
    across_low, across_high = _range(region, _other(along))
    cells: list[Cell] = []
    for end in dict.fromkeys((low, high)):
        for across in range(across_low, across_high + 1):
            column = _column(_other(along), across, end)
            course = skin.get(column)
            if course is None:
                continue
            for y in range(base, course.top - course.depth + 1):
                cells.append(Cell(column[0], y, column[1]))
    return cells


def _cells(skin: Skin) -> Iterator[tuple[Cell, Role, dict[str, str]]]:
    for (x, z), course in skin.items():
        for offset in range(course.depth):
            if offset:
                yield Cell(x, course.top - offset, z), Role.SECONDARY, {}
                continue
            properties = (
                {} if course.facing is None else {"facing": str(course.facing), "half": BOTTOM}
            )
            yield Cell(x, course.top, z), course.role, properties


def _extent(footprint: Region, base: int, skin: Skin) -> Region:
    top = max(course.top for course in skin.values())
    return Region.corners(
        (footprint.min.x, base, footprint.min.z), (footprint.max.x, top, footprint.max.z)
    )


def _footprint(region: Region, overhang: int) -> Region:
    if overhang < 0:
        raise BadRoof(
            f"an overhang hangs outward or not at all, and overhang is {overhang}; a roof that "
            f"stopped short of its walls is a smaller region, not a negative overhang"
        )
    return region.outset(overhang, y=0)


def _pitched(pitch: int) -> None:
    if pitch < 1:
        raise BadRoof(
            f"a roof rises at least one cell per cell of run, and pitch is {pitch}; pitch is "
            f"whole blocks of rise, so one is 45 degrees and two is steeper"
        )


def _spanned(footprint: Region, slope: str) -> int:
    span = footprint.width if slope == AXIS_X else footprint.length
    if span < MIN_SPAN:
        raise BadRoof(
            f"a roof needs at least {MIN_SPAN} cells to slope across, and the footprint "
            f"{footprint.size} spans {span} on {slope}; widen the walls or add an overhang"
        )
    return span


def _longer(region: Region) -> Ridge:
    """The ridge along the longer wall, ties to east-west, which is what a builder does."""
    return Ridge.EAST_WEST if region.width >= region.length else Ridge.NORTH_SOUTH


def _facings(slope: str) -> tuple[Direction, Direction]:
    """Which way the row at the low end of the slope points, and the row at the high end."""
    if slope == AXIS_Z:
        return Direction.SOUTH, Direction.NORTH
    return Direction.EAST, Direction.WEST


def _column(slope: str, position: int, other: int) -> Column:
    return (other, position) if slope == AXIS_Z else (position, other)


def _other(axis: str) -> str:
    return AXIS_Z if axis == AXIS_X else AXIS_X


def _range(region: Region, axis: str) -> tuple[int, int]:
    if axis == AXIS_X:
        return region.min.x, region.max.x
    return region.min.z, region.max.z


def _written_order(written: tuple[Cell, Role, dict[str, str]]) -> tuple[int, int, int]:
    return _cell_order(written[0])


def _cell_order(cell: Cell) -> tuple[int, int, int]:
    return (cell.y, cell.z, cell.x)
