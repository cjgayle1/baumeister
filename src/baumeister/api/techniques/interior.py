"""Interior fittings: the flight that cuts its own well and rails it, the fireplace on the room
side of a stack, a cluster of furniture laid against a wall, and lamps spaced through a room on
supports that hold them.

The early cottage's author needed three primitives and three invariants held in their head to
get one stair right: two `floor` calls with a deliberate gap between them, a `stair_run` whose
top tread had to land in the upper floor course, and a loop of `place` for the rail. `stairwell`
takes exactly what `stair_run` takes, because all three invariants are functions of that region
and `facing`: the top tread is in the top course, so the top course is the upper floor; the floor
over the treads within `headroom` of the top is what a climber's head hits, so that is the well;
the floor around the well and the top tread is where a rail stands, less the cell the climber
steps off onto. Lint's own stairwell rule, a stair standing in the opening's columns, is
satisfied by construction.

A hearth is the inside face of a chimney and composes with it by sharing its convention. The
chimney's firebox is the wall face less a jamb each side, two courses, two deep. `hearth` takes
that same face, reads the cavity's depth and course count from the roof module's constants so
the two cannot drift, carves what is still solid and leaves what a chimney already opened, and
dresses the room side. Over a chimney it finds the cavity open and adds the dressing; in a plain
stack it makes the whole fireplace.

Furniture is a cluster over a footprint facing into the room: the back edge is against the wall
and everything is laid from the back edge into the room and from the low end of the run up. Every
piece goes through `place`, which checks its support, so a bed is never floating and a cluster is
never a raw placement.

The block says where a light mounts. `light_rhythm` reads `support_of` and hangs a hanging
lantern from the region's top course, stands a standing one on its bottom course, and sets a wall
torch on the region's perimeter at its top course facing into the room. Positions are spaced by
`offsets`, the arithmetic every other rhythm in the package uses, and each is placed only where
`supported` says the support holds. A call that could place nothing is refused rather than left
dark, and a call that placed something is what clears the unlit-room finding.

A flight, a jamb, a bressummer, a hearthstone, a piece of furniture and a lamp all go through the
primitive that names them; a carve is written through massing's unregistered writer under the
technique's own name, so lint's carve share can tell the technique's opening from an author's
`box(..., "air")`, and the mantel shelf is the one cell no primitive names and is written through
the raw verbs under the technique's own name. `stairwell` refuses with `BadRun`, because it is a
flight with more; the other three refuse with `BadFurnishing`, this module's own error. Support
refusals come from `place` and `light` unchanged.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.interior import BadRun, Support, light, place, stair_run, support_of, tread
from baumeister.api.interior import supported as holds
from baumeister.api.massing import beam, box, carve, floor, pillar
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.openings import offsets
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import technique
from baumeister.api.techniques.openings import Face
from baumeister.api.techniques.roof import FIREBOX_DEPTH
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import AIR, Cell
from baumeister.registry import default_registry

AXIS: Final = "axis"
UPRIGHT: Final = "y"
SLAB_TYPE: Final = "type"
TOP: Final = "top"
BOTTOM: Final = "bottom"
FACING: Final = "facing"
PART: Final = "part"
HEAD: Final = "head"
FOOT: Final = "foot"
MIN_FLIGHT: Final = 2
MIN_HEARTH_RUN: Final = 3
MIN_HEARTH_COURSES: Final = 2
MIN_PITCH: Final = 2
BED_DEPTH: Final = 2
RUG_DEPTH: Final = 3
STAND_RUN: Final = 2
TABLE_RUN: Final = 2
TABLE_HEIGHT: Final = 2
BENCH_DEPTH: Final = 3
SHELF_HEIGHT: Final = 2
DEFAULT_LAMP: Final = "lantern[hanging=true]"
FIRE: Final = "campfire"


class BadFurnishing(ApiError):
    """A hearth, a cluster or a light rhythm was asked for from a region, a material or a
    block that cannot carry it."""


class Cluster(StrEnum):
    """A furniture cluster `furnish` lays: a bed nook, a table with seating, a counter."""

    BED = "bed"
    TABLE = "table"
    COUNTER = "counter"


@technique
def stairwell(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    facing: Direction,
    railing: Materials | None = None,
    headroom: int = 2,
    stringer: Materials | None = None,
) -> Region:
    """A flight that cuts its own opening in the floor above and rails the edge of it.

    `region` is the flight exactly as `stair_run` takes it, and its top course is the upper
    floor: the top tread lands in that course and a climber steps off it one cell further along
    `facing`, the direction of travel going up. `materials` and `stringer` go to `stair_run`
    unchanged. The well is the floor over the treads within `headroom` courses of the top, the
    cells a climber's head would hit, and nothing more, so a long flight under a deck opens the
    smallest hole that clears a head. `railing` is a fence or a wall stood on the floor around
    the well and the top tread, one post per cell, drawn per post, with the landing cell left
    open; `None` rails nothing. A post stands only where the floor is placed and the cell over
    it is air, so a wall that runs on past the floor gets no post on its top.

    A flight with no floor over it is refused naming the course, because a stairwell is a hole
    in a floor; a flight of one tread is refused as a step. Lint reads the result as a
    stairwell, so the storey above counts as reached. Returns the region grown one cell on both
    horizontal axes and one course up, which is the box the rail may have written.
    """
    if region.height < MIN_FLIGHT:
        raise BadRun(
            f"a stairwell is a flight of at least {MIN_FLIGHT} treads with a floor over it, and "
            f"this region is {region.height} course tall, which is a step"
        )
    if headroom < 1:
        raise BadRun(
            f"headroom is how many courses under the floor a climber's head needs, so it is at "
            f"least 1, and it is {headroom}"
        )
    top = region.max.y
    well = _well(region, facing, headroom) if _climbs(region, facing) else frozenset[Cell]()
    if well and all(b.get_block(*cell).name == AIR.name for cell in well):
        raise BadRun(
            f"a stairwell is a hole in a floor, and there is no floor at course {top} over this "
            f"flight; lay the upper floor first, with the flight's top course at its course"
        )
    stair_run(b, region, materials, facing=facing, stringer=stringer)
    for cell in sorted(well, key=_reading_order):
        carve(b, Region(min=cell, max=cell))
    if railing is not None:
        rail = MaterialSet.of(railing)
        for cell in _rail(b, region, facing, well):
            place(b, cell, rail.pick(b.rng))
    return Region.corners(
        (region.min.x - 1, region.min.y, region.min.z - 1),
        (region.max.x + 1, top + 1, region.max.z + 1),
    )


@technique
def hearth(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    fire: str | BlockState | None = FIRE,
    depth: int = FIREBOX_DEPTH,
) -> Region:
    """The fireplace on the room side of a stack: firebox, lining, hearthstone, jambs,
    bressummer, mantel and fire.

    `region` is the stack's room-side face at the firebox courses, jambs included, one cell thick
    on the axis `outward` names, which is the way the fire opens into the room. That is the same
    face a chimney's firebox opens through, so hand both calls the same shape: over a chimney
    this finds the cavity already open and dresses it, and in a solid stack it makes the whole
    fireplace. The cavity is the run less a jamb each side, `depth` cells back from the face;
    the row behind it is the back and must be placed already, because a firebox with nothing
    behind it is a hole to the outside.

    `primary` is the surround, a jamb each side and a bressummer over the run, a log standing
    upright and lying along. `secondary` lines the back and lays the hearthstone under the
    cavity and one cell into the room, and wins over the chimney's lining where the two differ.
    `trim`, when declared, is a mantel shelf one cell into the room at the bressummer's course,
    a slab sat `type=top`. `fire` is lit on the cavity's inner cell at the run's centre through
    `light`, `None` for none. A run under three or a face under two courses is refused. Returns
    the box from the back row and the hearthstone to the mantel's course.
    """
    face = Face.of(region, outward, BadFurnishing, "a hearth")
    low, high = face.span()
    if high - low + 1 < MIN_HEARTH_RUN:
        raise BadFurnishing(
            f"a hearth is a jamb, a fire and a jamb, so its face runs at least {MIN_HEARTH_RUN} "
            f"cells, and this one runs {high - low + 1}"
        )
    if region.height < MIN_HEARTH_COURSES:
        raise BadFurnishing(
            f"a firebox is at least {MIN_HEARTH_COURSES} courses tall, and this face is "
            f"{region.height}"
        )
    if depth < 1:
        raise BadFurnishing(f"a firebox is at least one cell deep, and depth is {depth}")
    palette = MaterialSet.of(materials)
    y0, y1 = region.min.y, region.max.y
    cavity = Region.corners(face.at(low + 1, y0), face.inside(face.at(high - 1, y1), depth - 1))
    back = Region.corners(
        face.inside(face.at(low + 1, y0), depth), face.inside(face.at(high - 1, y1), depth)
    )
    for cell in back.cells():
        if b.get_block(*cell).name == AIR.name:
            raise BadFurnishing(
                f"a firebox needs a solid back, and {tuple(cell)} behind the cavity is air; a "
                f"fireplace in a wall with nothing behind it is a hole to the outside, so build "
                f"the stack {depth + 1} cells deep or shallow the firebox"
            )
    carve(b, cavity)
    box(b, back, palette, role=Role.SECONDARY)
    floor(b, cavity.face(Direction.DOWN).moved(y=-1), palette, role=Role.SECONDARY)
    room_side = Region.corners(
        face.outside(face.at(low + 1, y0 - 1)), face.outside(face.at(high - 1, y0 - 1))
    )
    floor(b, room_side, palette, role=Role.SECONDARY)
    for side in (low, high):
        pillar(b, face.box(side, side, y0, y1), _oriented(palette, AXIS, UPRIGHT))
    beam(b, face.box(low, high, y1 + 1, y1 + 1), _oriented(palette, AXIS, face.along))
    if palette.declared(Role.TRIM):
        for position in range(low, high + 1):
            cell = face.outside(face.at(position, y1 + 1))
            b.set_block(
                cell.x, cell.y, cell.z, _with(palette.pick(b.rng, Role.TRIM), SLAB_TYPE, TOP)
            )
    if fire is not None:
        inner = face.inside(face.at((low + high) // 2, y0), depth - 1)
        light(b, inner, fire)
    return Region.corners(
        face.outside(face.at(low, y0 - 1)), face.inside(face.at(high, y1 + 1), depth)
    )


@technique
def furnish(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    cluster: Cluster,
    facing: Direction,
) -> Region:
    """One cluster of furniture over a footprint, its back against a wall, facing into the room.

    `region` is the footprint the cluster stands on, its bottom course the course you stand on;
    `facing` is the way the cluster faces into the room, so the edge of the region behind it is
    against the wall, and the pieces are laid from that edge into the room and from the low end
    of the run up. Move the region to move the cluster. `cluster` picks the layout and what each
    role is:

    `Cluster.BED`: `primary` is a bed, head at the wall; `secondary` a stand beside the head;
    `trim` a rug at the foot. Two deep, two across for the stand, three deep for the rug.
    `Cluster.TABLE`: `primary` the top, a slab sat `type=bottom` on the second course;
    `secondary` a leg at each end; `trim` a bench each side, a stair facing the table. Two
    across and two tall, three deep for the benches.
    `Cluster.COUNTER`: `primary` a run along the wall, one draw per cell so a weighted list
    mixes barrels and work blocks, each facing into the room; `secondary` a shelf over it at
    the region's top course, a slab sat `type=top`, needing two courses.

    Every piece is a `place`, so every support is checked and nothing is raw. A footprint too
    small for the cluster or for a declared role is refused naming the size that works; a bed
    whose `primary` is not a bed is refused. Returns the region.
    """
    if facing not in HORIZONTAL:
        raise BadFurnishing(
            f"a cluster faces into the room through one of the four walls, and facing is "
            f"{facing}; it is one of {', '.join(HORIZONTAL)}"
        )
    palette = MaterialSet.of(materials)
    lay = _Layout(region, facing)
    if cluster is Cluster.BED:
        _bed(b, lay, palette)
    elif cluster is Cluster.TABLE:
        _table(b, lay, palette)
    else:
        _counter(b, lay, palette)
    return region


@technique
def light_rhythm(
    b: BuildContext,
    region: Region,
    block: str | BlockState = DEFAULT_LAMP,
    *,
    pitch: int = 4,
    margin: int = 1,
) -> tuple[Region, ...]:
    """Lamps spaced through a room on supports that hold them, which is what lights it.

    `block` is one lamp, as `light` takes it, and it decides the mount: a hanging lantern hangs
    from the region's top course, a standing lantern or a torch stands on its bottom course, and
    a wall torch sits on the region's perimeter at its top course facing into the room, so hand
    it the room's interior. Positions are spaced `pitch` cells apart across the footprint, or
    along each wall, centred, with `margin` cells kept clear at each end and the corners left to
    neither wall.

    A position whose support does not hold, a lantern under a hole in the ceiling, is skipped,
    and the rest are lit; a call that lit nothing is refused naming the block and the region. A
    block that needs no support, or one that lies on anything, is refused, because a rhythm
    hangs lamps from something. A lit room is what clears the unlit-room finding. Returns one
    single-cell region per lamp, in the order written.
    """
    if pitch < MIN_PITCH:
        raise BadFurnishing(
            f"pitch is the distance from one lamp to the next, so it is at least {MIN_PITCH}, "
            f"and it is {pitch}"
        )
    if margin < 0:
        raise BadFurnishing(
            f"margin is a count of cells kept clear at each end, so it is never below zero, and "
            f"it is {margin}"
        )
    mount = _mount(block)
    lit: list[Region] = []
    for at, toward in _positions(region, mount, pitch, margin):
        if holds(b, at, block, facing=toward):
            lit.append(light(b, at, block, facing=toward))
    if not lit:
        raise BadFurnishing(
            f"nothing holds {_name(block)} anywhere in {region.size} at {tuple(region.min)} at a "
            f"pitch of {pitch} with a margin of {margin}; give the rhythm the room's interior, "
            f"with a ceiling, a floor or a wall for the lamp to mount on"
        )
    return tuple(lit)


def _climbs(region: Region, facing: Direction) -> bool:
    """Whether `stair_run` will accept the flight; when it will not, it refuses in its own
    words and nothing here is judged first."""
    if facing not in HORIZONTAL:
        return False
    run = region.width if facing in (Direction.EAST, Direction.WEST) else region.length
    return run == region.height


def _well(region: Region, facing: Direction, headroom: int) -> frozenset[Cell]:
    top = region.max.y
    well: set[Cell] = set()
    for step in range(region.height):
        y = region.min.y + step
        if top - headroom <= y <= top - 1:
            well |= {Cell(cell.x, top, cell.z) for cell in tread(region, facing, step).cells()}
    return frozenset(well)


def _rail(b: BuildContext, region: Region, facing: Direction, well: frozenset[Cell]) -> list[Cell]:
    """Where the posts go: one course over every floor cell four-adjacent to the well or the top
    tread, less those cells themselves and the landing, where the floor is placed and the cell
    over it is air."""
    top = region.max.y
    top_tread = frozenset(tread(region, facing, region.height - 1).cells())
    dx, _, dz = facing.step
    landing = frozenset(Cell(cell.x + dx, top, cell.z + dz) for cell in top_tread)
    edge = well | top_tread
    around = {
        Cell(cell.x + sx, top, cell.z + sz)
        for cell in edge
        for sx, sz in ((1, 0), (-1, 0), (0, 1), (0, -1))
    }
    posts: list[Cell] = []
    for cell in sorted(around - edge - landing, key=_reading_order):
        over = Cell(cell.x, top + 1, cell.z)
        if b.get_block(*cell).name != AIR.name and b.get_block(*over).name == AIR.name:
            posts.append(over)
    return posts


def _mount(block: str | BlockState) -> Support:
    supports = support_of(block)
    if Support.NONE in supports or Support.GROUND in supports:
        raise BadFurnishing(
            f"{_name(block)} is not a lamp on a support: a rhythm hangs a hanging lantern from "
            f"the ceiling, stands a lantern or a torch on the floor, or sets a wall torch on the "
            f"walls, and this block "
            f"{'lies on anything' if Support.GROUND in supports else 'needs nothing'}"
        )
    for mount in (Support.CEILING, Support.WALL, Support.FLOOR):
        if mount in supports:
            return mount
    raise BadFurnishing(f"{_name(block)} names no support a rhythm can mount on")


def _positions(
    region: Region, mount: Support, pitch: int, margin: int
) -> list[tuple[Cell, Direction | None]]:
    if mount is Support.WALL:
        return _along_walls(region, pitch, margin)
    y = region.max.y if mount is Support.CEILING else region.min.y
    columns = offsets(region.width, 1, pitch - 1, margin)
    rows = offsets(region.length, 1, pitch - 1, margin)
    return [
        (Cell(region.min.x + column, y, region.min.z + row), None)
        for row in rows
        for column in columns
    ]


def _along_walls(region: Region, pitch: int, margin: int) -> list[tuple[Cell, Direction | None]]:
    corners = {(x, z) for x in (region.min.x, region.max.x) for z in (region.min.z, region.max.z)}
    found: list[tuple[Cell, Direction | None]] = []
    for side in HORIZONTAL:
        line = region.face(side).face(Direction.UP)
        along_x = side in (Direction.NORTH, Direction.SOUTH)
        run = line.width if along_x else line.length
        for offset in offsets(run, 1, pitch - 1, margin):
            cell = (
                Cell(line.min.x + offset, line.min.y, line.min.z)
                if along_x
                else Cell(line.min.x, line.min.y, line.min.z + offset)
            )
            if (cell.x, cell.z) in corners:
                continue
            found.append((cell, side.opposite))
    return found


class _Layout:
    """A cluster's footprint read against the way it faces: `a` across the run from its low
    end, `d` rows from the back edge into the room, both counted from zero."""

    def __init__(self, region: Region, facing: Direction) -> None:
        self.region = region
        self.facing = facing
        self.y = region.min.y
        deep_on_z = facing in (Direction.NORTH, Direction.SOUTH)
        self.across = region.width if deep_on_z else region.length
        self.depth = region.length if deep_on_z else region.width

    def at(self, a: int, d: int, y: int | None = None) -> Cell:
        course = self.y if y is None else y
        region, facing = self.region, self.facing
        if facing is Direction.SOUTH:
            return Cell(region.min.x + a, course, region.min.z + d)
        if facing is Direction.NORTH:
            return Cell(region.min.x + a, course, region.max.z - d)
        if facing is Direction.EAST:
            return Cell(region.min.x + d, course, region.min.z + a)
        return Cell(region.max.x - d, course, region.min.z + a)

    def needs(self, what: str, *, across: int = 1, depth: int = 1, height: int = 1) -> None:
        if self.across < across or self.depth < depth or self.region.height < height:
            raise BadFurnishing(
                f"{what} needs a footprint at least {across} across, {depth} deep and {height} "
                f"tall, and this region is {self.across} across, {self.depth} deep and "
                f"{self.region.height} tall as it faces {self.facing}"
            )


def _bed(b: BuildContext, lay: _Layout, palette: MaterialSet) -> None:
    lay.needs("a bed nook", depth=BED_DEPTH)
    for state in palette.blocks(Role.PRIMARY):
        if PART not in _carried(state.name):
            raise BadFurnishing(
                f"a bed nook's primary role is a bed, and {state.name} is not one: it carries no "
                f"part property to say which end is the head"
            )
    if palette.declared(Role.SECONDARY):
        lay.needs("a bed nook with a stand", across=STAND_RUN, depth=BED_DEPTH)
    if palette.declared(Role.TRIM):
        lay.needs("a bed nook with a rug", depth=RUG_DEPTH)
    toward = str(lay.facing.opposite)
    bed = palette.pick(b.rng)
    place(b, lay.at(0, 0), bed.with_properties(facing=toward, part=HEAD))
    place(b, lay.at(0, 1), bed.with_properties(facing=toward, part=FOOT))
    if palette.declared(Role.SECONDARY):
        place(b, lay.at(1, 0), palette.pick(b.rng, Role.SECONDARY))
    if palette.declared(Role.TRIM):
        place(b, lay.at(0, 2), palette.pick(b.rng, Role.TRIM))


def _table(b: BuildContext, lay: _Layout, palette: MaterialSet) -> None:
    lay.needs("a table", across=TABLE_RUN, height=TABLE_HEIGHT)
    if palette.declared(Role.TRIM):
        lay.needs("a table with benches", across=TABLE_RUN, depth=BENCH_DEPTH)
    d = lay.depth // 2
    for a in (0, lay.across - 1):
        place(b, lay.at(a, d), _with(palette.pick(b.rng, Role.SECONDARY), AXIS, UPRIGHT))
    for a in range(lay.across):
        place(b, lay.at(a, d, lay.y + 1), _with(palette.pick(b.rng), SLAB_TYPE, BOTTOM))
    if palette.declared(Role.TRIM):
        for row, toward in ((d - 1, lay.facing.opposite), (d + 1, lay.facing)):
            for a in range(lay.across):
                seat = palette.pick(b.rng, Role.TRIM)
                place(
                    b,
                    lay.at(a, row),
                    seat,
                    facing=toward if FACING in _carried(seat.name) else None,
                )


def _counter(b: BuildContext, lay: _Layout, palette: MaterialSet) -> None:
    lay.needs("a counter")
    if palette.declared(Role.SECONDARY):
        lay.needs("a counter with a shelf", height=SHELF_HEIGHT)
    for a in range(lay.across):
        drawn = palette.pick(b.rng)
        toward = lay.facing if FACING in _carried(drawn.name) else None
        place(b, lay.at(a, 0), drawn, facing=toward)
    if palette.declared(Role.SECONDARY):
        for a in range(lay.across):
            shelf = palette.pick(b.rng, Role.SECONDARY)
            place(b, lay.at(a, 0, lay.region.max.y), _with(shelf, SLAB_TYPE, TOP))


def _oriented(materials: MaterialSet, key: str, value: str) -> MaterialSet:
    """The primary role with `key=value` written on every block of it that carries the
    property, so a log jamb stands upright and a log bressummer lies along the run."""
    written = tuple(
        (_with(state, key, value), weight) for state, weight in materials.roles[Role.PRIMARY]
    )
    return MaterialSet(roles={Role.PRIMARY: written})


def _with(state: BlockState, key: str, value: str) -> BlockState:
    if key in _carried(state.name):
        return state.with_properties(**{key: value})
    return state


def _carried(name: str) -> frozenset[str]:
    registry = default_registry()
    if not registry.has(name):
        return frozenset()
    return frozenset(registry.entry(name).properties)


def _name(block: str | BlockState) -> str:
    return block.name if isinstance(block, BlockState) else BlockState.parse(block).name


def _reading_order(cell: Cell) -> tuple[int, int, int]:
    return (cell.y, cell.z, cell.x)
