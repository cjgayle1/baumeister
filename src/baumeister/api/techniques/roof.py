"""Roof additions: the outshot, the trim, the stack and the dormer that turn a bare skin into a
roof somebody built. Build the roof first; every technique here reads it out of the grid and
adds to it, and a chimney or a dormer punches through whatever is there.

The early cottage's author wrote a lean-to as three beams of pre-oriented stairs because nothing
in the vocabulary falls shallower than 45 degrees, built a chimney out of eleven calls and had to
know to build it after the roof, and did not attempt a dormer at all. The four techniques here
are those compositions named, and each reads the roof rather than being told about it: `Skin`
is a roof as the grid holds it, the highest placed cell of every column within the region a roof
primitive returned, and from it a trim finds the eaves and the verges of a gable, a hip or a shed
without being told which it has, and a dormer finds the course it stands on.

`lean_to` composes the fall the roof primitives refuse. Each course is two cells deep along the
fall, a stair from `primary` on the uphill cell pointing at the wall and a bottom slab from
`secondary` on the downhill cell, so the profile rises half a block per cell and reads as one
shallow slope. A set whose primary is not a stair or whose secondary is not a slab is refused,
because a half-pitch skin is exactly those two shapes and nothing else.

No technique here writes `shape`. A dormer's valley is two skins meeting at equal height with the
main stair kept in the meeting cell: the finalizer shapes it, and the paste lane proves the game
agrees. A chimney's pot is a ring of wall blocks around an open flue, and its connections are the
finalizer's too.

A course of skin and a weathered stair are written through the raw verbs under the technique's own
name, and a carve, the dormer's cut and a chimney's flue and firebox, through massing's
unregistered writer under the technique's own name, so lint's carve share can tell the technique's
opening from an author's `box(..., "air")`; a post, a plate, a shaft, a ring, a light and a
dormer's glazing go through the primitive that names them. Every cell is labelled and nothing here
is a raw placement. `lean_to`, `roof_trim` and `dormer` refuse with `BadRoof`, because they are
roofs by another name; `chimney` refuses with `BadChimney`, this module's own error.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.interior import light
from baumeister.api.massing import beam, box, carve, floor, pillar, walls
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.openings import GLAZING, window
from baumeister.api.postprocess import carried
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import technique
from baumeister.api.roofs import BadRoof
from baumeister.api.techniques.openings import Face
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.grid import AIR, Cell
from baumeister.registry import ShapeFamily, default_registry

FACING: Final = "facing"
HALF: Final = "half"
BOTTOM: Final = "bottom"
SLAB_TYPE: Final = "type"
TOP: Final = "top"
AXIS: Final = "axis"
UPRIGHT: Final = "y"
FIRE: Final = "campfire"
MIN_STACK: Final = 2
FLUE_STACK: Final = 3
MIN_RUN: Final = 3
MIN_DORMER: Final = 3
DRIP_BELOW_TOP: Final = 2
FIREBOX_COURSES: Final = 2
FIREBOX_DEPTH: Final = 2
POT_CLEARANCE: Final = 3
"""Courses a stack needs above its firebox's flue bottom: the drip, a course, and the pot."""
PROBE: Final = 8
"""How far under a dormer's face the standing check looks for the main skin before it says
there is no roof there, so a face a few courses too high is told the course to start at."""

Column = tuple[int, int]


class BadChimney(ApiError):
    """A chimney was asked for from a stack, a firebox or a hearth that cannot carry one."""


@dataclass(frozen=True)
class Skin:
    """A roof as read from the grid: for every column of the footprint, the highest placed cell
    within the region's courses and the lowest placed cell under it, or nothing where the column
    is empty."""

    region: Region
    tops: Mapping[Column, int]
    bottoms: Mapping[Column, int]

    @classmethod
    def read(cls, b: BuildContext, region: Region, refuse: type[ApiError], what: str) -> Skin:
        tops: dict[Column, int] = {}
        bottoms: dict[Column, int] = {}
        for x in range(region.min.x, region.max.x + 1):
            for z in range(region.min.z, region.max.z + 1):
                placed = [
                    y
                    for y in range(region.min.y, region.max.y + 1)
                    if b.get_block(x, y, z).name != AIR.name
                ]
                if placed:
                    tops[(x, z)] = placed[-1]
                    bottoms[(x, z)] = placed[0]
        if not tops:
            raise refuse(
                f"{what} reads the roof out of its region, and nothing is placed in "
                f"{region.size} at {tuple(region.min)}; build the roof first and hand this call "
                f"the region the roof returned"
            )
        return cls(region=region, tops=tops, bottoms=bottoms)

    def top(self) -> int:
        """The highest course anything sits at."""
        return max(self.tops.values())

    def lowest(self) -> int:
        """The lowest course a column tops out at: the eave."""
        return min(self.tops.values())

    def edge(self, side: Direction) -> tuple[Column, ...]:
        """The placed columns along one boundary line of the footprint."""
        low, high = self.region.min, self.region.max
        if side in (Direction.NORTH, Direction.SOUTH):
            z = low.z if side is Direction.NORTH else high.z
            line = [(x, z) for x in range(low.x, high.x + 1)]
        else:
            x = low.x if side is Direction.WEST else high.x
            line = [(x, z) for z in range(low.z, high.z + 1)]
        return tuple(column for column in line if column in self.tops)

    def is_eave(self, side: Direction) -> bool:
        """Every placed column on the line tops out at the skin's lowest course."""
        heights = {self.tops[column] for column in self.edge(side)}
        return heights == {self.lowest()}

    def is_verge(self, side: Direction) -> bool:
        """The heights along the line vary: the line climbs a slope."""
        return len({self.tops[column] for column in self.edge(side)}) > 1


@technique
def lean_to(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    depth: int = 3,
    overhang: int = 1,
    posts: Materials | None = None,
    plate: bool = True,
    ends: Materials | None = None,
) -> Region:
    """An outshot leaning on a wall: a half-pitch roof falling away from it, under the main eave.

    `region` is the face of the wall the outshot leans on, one cell thick on the axis `outward`
    names, which is the way the roof falls; `SHELL.face(Direction.SOUTH)` is the usual way to
    get one. The skin's top course is the wall's head, so it always sits under a roof whose eave
    is one above that. `depth` is how many cells the outshot reaches from the wall and
    `overhang` how many the roof hangs past that.

    Each course is two cells deep along the fall: a stair from `primary` on the uphill cell,
    pointing at the wall, then a bottom slab from `secondary` on the downhill cell, so the roof
    drops half a block per cell. Anything but stairs on `primary` or a slab on `secondary` is
    refused naming it, as is a fall that would reach the ground.

    `posts` stands a post at each end of the outer edge and lays a plate between them at head
    height. The wall, the skin, that plate and anything at the foot can close a one-high pocket,
    which the build derives as a storey and reports sealed, unlit and unreachable at once;
    `plate=False` stands the posts alone. `ends` closes the two sides under the skin from the
    wall to the outer edge. Either left out is left open. Returns the box from the ground at the
    wall to the outer edge of the skin.
    """
    face = Face.of(region, outward, BadRoof, "a lean-to")
    if depth < 1:
        raise BadRoof(f"a lean-to reaches at least one cell from its wall, and depth is {depth}")
    if overhang < 0:
        raise BadRoof(
            f"an overhang hangs outward or not at all, and overhang is {overhang}; a shorter "
            f"roof is a smaller depth, not a negative overhang"
        )
    palette = MaterialSet.of(materials)
    _shaped(palette, Role.PRIMARY, ShapeFamily.STAIRS, "a lean-to's skin")
    _shaped(palette, Role.SECONDARY, ShapeFamily.SLAB, "a lean-to's skin")
    low, high = face.span()
    ground, top = region.min.y, region.max.y
    reach = depth + overhang
    lowest = top - _course(reach)
    if lowest <= ground + 1:
        raise BadRoof(
            f"a lean-to {depth} deep with an overhang of {overhang} falls {_course(reach)} "
            f"courses from the wall's head, which reaches the ground on a wall {region.height} "
            f"courses tall; the outshot needs a wall at least {_course(reach) + 3} courses tall "
            f"to lean on, or a shallower depth"
        )
    for k in range(1, reach + 1):
        y = top - _course(k)
        for position in range(low, high + 1):
            cell = face.outside(face.at(position, y), k)
            if k % 2:
                state = palette.pick(b.rng, Role.PRIMARY).with_properties(
                    facing=str(outward.opposite), half=BOTTOM
                )
            else:
                state = palette.pick(b.rng, Role.SECONDARY).with_properties(type=BOTTOM)
            b.set_block(cell.x, cell.y, cell.z, state)
    if ends is not None:
        for k in range(1, depth + 1):
            head = top - _course(k) - 1
            for position in (low, high):
                foot = face.outside(face.at(position, ground), k)
                box(b, Region.corners(foot, Cell(foot.x, head, foot.z)), ends)
    if posts is not None:
        head = top - _course(depth) - 1
        upright = MaterialSet.of(posts)
        for position in (low, high):
            foot = face.outside(face.at(position, ground), depth)
            pillar(
                b,
                Region.corners(foot, Cell(foot.x, head, foot.z)),
                _oriented(upright, AXIS, UPRIGHT),
            )
        if plate:
            beam(
                b,
                Region.corners(
                    face.outside(face.at(low, head), depth),
                    face.outside(face.at(high, head), depth),
                ),
                _oriented(upright, AXIS, face.along),
            )
    return Region.corners(
        face.outside(face.at(low, ground), 1), face.outside(face.at(high, top), reach)
    )


@technique
def roof_trim(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    verge: bool = True,
    fascia: bool = True,
    ridge: bool = True,
) -> Region:
    """Barge boards, fascia and a ridge line over a roof already built, read off the grid.

    `region` is what the roof primitive returned. The trim reads the roof's four edges from it:
    an edge whose columns all top out at the lowest course is an eave, an edge whose heights
    climb is a verge, and an edge that is neither, a shed's high side, is left alone. A gable
    has two of each, a hip four eaves, a flat roof four eaves and no ridge.

    `verge` re-lays every stair along a verge from `primary`, keeping its facing and half, which
    is the barge board. `fascia` hangs a top slab from `secondary` under every eave cell that has
    air beneath it, so a roof with no overhang gets no fascia because the wall is there. `ridge`
    dresses the highest course from `trim`: a ridge line or a hip's peak is re-laid in it, and
    where two courses meet at the top, an even span or a shed's high edge, it is laid one course
    above them as a cap. Each flag switches its part off; all three off is refused. Returns the
    region grown one course down and one up.
    """
    if not (verge or fascia or ridge):
        raise BadRoof(
            "verge, fascia and ridge are all off, which is no trim at all; leave at least one on"
        )
    skin = Skin.read(b, region, BadRoof, "a roof trim")
    palette = MaterialSet.of(materials)
    registry = default_registry()
    if verge:
        for side in HORIZONTAL:
            if not skin.is_verge(side):
                continue
            for x, z in skin.edge(side):
                found = b.get_block(x, skin.tops[(x, z)], z)
                if registry.family(found.name) is ShapeFamily.STAIRS:
                    b.set_block(x, skin.tops[(x, z)], z, carried(found, palette.pick(b.rng)))
    if fascia:
        for side in HORIZONTAL:
            if not skin.is_eave(side):
                continue
            for x, z in skin.edge(side):
                under = skin.bottoms[(x, z)] - 1
                if b.get_block(x, under, z).name == AIR.name:
                    drawn = palette.pick(b.rng, Role.SECONDARY)
                    b.set_block(x, under, z, _with(drawn, SLAB_TYPE, TOP))
    if ridge and skin.top() > skin.lowest():
        peak = [column for column, y in skin.tops.items() if y == skin.top()]
        states = {column: b.get_block(column[0], skin.top(), column[1]) for column in peak}
        if all(registry.family(state.name) is ShapeFamily.STAIRS for state in states.values()):
            for x, z in sorted(peak, key=_column_order):
                b.set_block(x, skin.top() + 1, z, palette.pick(b.rng, Role.TRIM))
        else:
            for x, z in sorted(peak, key=_column_order):
                found = states[(x, z)]
                b.set_block(x, skin.top(), z, carried(found, palette.pick(b.rng, Role.TRIM)))
    return Region.corners(
        (region.min.x, region.min.y - 1, region.min.z),
        (region.max.x, region.max.y + 1, region.max.z),
    )


@technique
def chimney(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    batter: int = 2,
    firebox: Direction | None = None,
    hearth: int | None = None,
    fire: str | BlockState | None = FIRE,
    flue: bool = True,
) -> Region:
    """A stack from its battered base to its pot, with a flue up the middle and a firebox at
    the bottom, built after the roof so it punches through.

    `region` is the stack: its footprint on the ground, from its base course to its pot course.
    Run it three courses over the ridge or more, so the drip two under the top clears it.
    `batter` is how many courses the base steps out, a cell per course as a plinth does. Base
    and shaft from `primary`, firebox lining from `secondary`, the drip ring from `trim`, the
    pot from `accent`, so a bare block is a whole stone chimney.

    A stack three or more across on both axes gets a flue up the middle, open at the pot. The
    firebox cavity belongs to the room it opens into, so the build lint reports that room open
    to the sky. `flue=False` builds the shaft solid instead.

    `firebox` is the way the fire opens into the room: stand the stack straddling the wall and
    the fire opens through it, and the base grows on the three other sides only so it never
    steps into the room. `hearth` is the course you stand on, given with `firebox` and refused
    without it: the cavity is two courses from there, two cells deep and the face's run less a
    jamb each side, on a hearthstone with a lined back, with `fire` (`None` for none) lit on its
    inner cell. Returns the base's box up to the pot.
    """
    footprint = region.face(Direction.DOWN)
    if footprint.width < MIN_STACK or footprint.length < MIN_STACK:
        raise BadChimney(
            f"a stack is at least {MIN_STACK} cells across on both axes, and this one is "
            f"{footprint.width} by {footprint.length} on the ground"
        )
    if batter < 0:
        raise BadChimney(
            f"batter is how many courses the base steps out, so it is never below zero, and it "
            f"is {batter}; 0 is a stack with no base"
        )
    if region.height < batter + POT_CLEARANCE + 1:
        raise BadChimney(
            f"a stack with a batter of {batter} needs at least {batter + POT_CLEARANCE + 1} "
            f"courses for its base, a shaft, the drip and the pot, and this region is "
            f"{region.height} tall"
        )
    if (firebox is None) != (hearth is None):
        raise BadChimney(
            "firebox and hearth go together: firebox is the way the fire opens and hearth the "
            "course you stand on in the room, and one without the other is half a fireplace"
        )
    palette = MaterialSet.of(materials)
    cavity = None if firebox is None or hearth is None else _cavity(region, firebox, hearth)
    for k in range(batter):
        grown = batter - k
        base = _grown(footprint, grown, away_from=firebox).moved(y=k)
        box(b, base, palette)
    shaft = Region.corners(footprint.min, Cell(footprint.max.x, region.max.y - 1, footprint.max.z))
    box(b, shaft, palette)
    drip = footprint.outset(1, y=0).moved(y=region.height - 1 - DRIP_BELOW_TOP)
    walls(b, drip, palette, thickness=1, role=Role.TRIM)
    walls(b, footprint.moved(y=region.height - 1), palette, thickness=1, role=Role.ACCENT)
    if flue and footprint.width >= FLUE_STACK and footprint.length >= FLUE_STACK:
        bottom = region.min.y + batter + 1 if cavity is None else cavity.max.y + 1
        core = footprint.inset(1, y=0)
        shot = Region.corners(
            Cell(core.min.x, bottom, core.min.z), Cell(core.max.x, region.max.y, core.max.z)
        )
        carve(b, shot)
    if cavity is not None and firebox is not None:
        carve(b, cavity)
        floor(b, cavity.face(Direction.DOWN).moved(y=-1), palette, role=Role.SECONDARY)
        back = cavity.face(firebox.opposite).moved(**_step(firebox.opposite))
        box(b, back, palette, role=Role.SECONDARY)
        if fire is not None:
            inner = cavity.face(firebox.opposite).face(Direction.DOWN)
            centre = Cell(
                (inner.min.x + inner.max.x) // 2, inner.min.y, (inner.min.z + inner.max.z) // 2
            )
            light(b, centre, fire)
    grown = footprint.outset(max(batter, 1), y=0)
    return Region.corners(grown.min, Cell(grown.max.x, region.max.y, grown.max.z))


@technique
def dormer(
    b: BuildContext,
    region: Region,
    materials: Materials,
    *,
    outward: Direction,
    walls: Materials,
    glazing: Materials | None = GLAZING,
    overhang: int = 1,
) -> Region:
    """A gabled dormer on a roof slope: front face, cheeks, light and its own little roof, with
    the main roof cut away behind the face and the valley left to the finalizer.

    `region` is the dormer's front face, one cell thick on the axis `outward` names, which is
    the way it looks down the slope, as wide as the dormer and as tall as the wall the window
    sits in. It must start exactly one course above the main skin at that plane; a face that
    does not is refused naming the course it should start at. `walls` is what the face and the
    cheeks are built of, `glazing` fills the face inset one column each side over all its
    courses (`None` for a blind face), and `overhang` is how far the dormer's roof reaches past
    its face.

    The dormer's roof is a gable at 45 degrees whose ridge runs back into the slope, from
    `primary` with a `trim` ridge line on an odd width, written only where it stands above the
    main skin; where the two meet at equal height the main stair is kept and the valley is
    shaped for you. The main skin behind the face, between the cheeks and under the dormer's
    roof, is cut to air: that is the hole a dormer is. Built for a 45 degree main roof. A width
    under three is refused. Returns the box from the overhang to the deepest cell written.
    """
    face = Face.of(region, outward, BadRoof, "a dormer")
    low, high = face.span()
    width = high - low + 1
    if width < MIN_DORMER:
        raise BadRoof(
            f"a dormer is a cheek, a light and a cheek, so it is at least {MIN_DORMER} cells "
            f"wide, and this face is {width}"
        )
    if overhang < 0:
        raise BadRoof(
            f"an overhang hangs outward or not at all, and overhang is {overhang}; a dormer "
            f"roof flush with its face is overhang=0"
        )
    palette = MaterialSet.of(materials)
    base, top = region.min.y, region.max.y
    half = width // 2
    ridge = top + 1 + half
    for position in range(low, high + 1):
        found = _skin_at(b, face, position, 0, base - PROBE, ridge)
        if found != base - 1:
            where = tuple(face.at(position, base))
            raise BadRoof(
                f"a dormer stands one course above the main skin, and at {where} the face "
                f"starts at {base} over a skin at {'nothing' if found is None else found}; "
                f"start the face at {'a course the roof holds' if found is None else found + 1}"
            )
    box(b, face.box(low, high, base, top), walls)
    if glazing is not None:
        window(b, face.box(low + 1, high - 1, base, top), glazing)
    deepest = 0
    for position in range(low, high + 1):
        crest = top + 1 + min(position - low, high - position)
        if crest > top + 1:
            box(b, face.box(position, position, top + 1, crest - 1), walls)
        k = 1
        while True:
            under = _skin_at(b, face, position, k, base, ridge)
            if under is None:
                raise BadRoof(
                    f"a dormer {width} wide with a face {region.height} tall runs off the roof "
                    f"{k} cells behind its face at run position {position}; the dormer is "
                    f"taller than the roof it sits on, so lower the face or narrow the dormer"
                )
            if under >= crest:
                break
            if position in (low, high):
                if under < top:
                    at = face.inside(face.at(position, under + 1), k)
                    box(b, Region.corners(at, Cell(at.x, top, at.z)), walls)
            else:
                cut = face.inside(face.at(position, under), k)
                carve(b, Region.corners(cut, cut))
            deepest = max(deepest, k)
            k += 1
        meeting = k
        for k in range(-overhang, meeting):
            cell = face.inside(face.at(position, crest), k)
            b.set_block(
                cell.x, cell.y, cell.z, _dormer_course(b, palette, face, position, low, high)
            )
    return Region.corners(
        face.outside(face.at(low, base), overhang), face.inside(face.at(high, ridge), deepest)
    )


def _skin_at(
    b: BuildContext, face: Face, position: int, k: int, base: int, ridge: int
) -> int | None:
    """The main skin's height `k` cells inward from the face plane at that run position: the
    highest placed cell scanning down from one above the dormer's ridge to one under `base`."""
    for y in range(ridge + 1, base - 2, -1):
        cell = face.inside(face.at(position, y), k)
        if b.get_block(cell.x, cell.y, cell.z).name != AIR.name:
            return y
    return None


def _dormer_course(
    b: BuildContext, palette: MaterialSet, face: Face, position: int, low: int, high: int
) -> BlockState:
    """A stair of the dormer's skin pointing at its ridge, or the trim on the centre column."""
    centre = (low + high) / 2
    if position == centre:
        return palette.pick(b.rng, Role.TRIM)
    if face.along == "x":
        toward = Direction.EAST if position < centre else Direction.WEST
    else:
        toward = Direction.SOUTH if position < centre else Direction.NORTH
    return palette.pick(b.rng).with_properties(facing=str(toward), half=BOTTOM)


def _cavity(region: Region, firebox: Direction, hearth: int) -> Region:
    if firebox not in HORIZONTAL:
        raise BadChimney(
            f"a firebox opens into a room through one of the four walls, and firebox is "
            f"{firebox}; it is one of {', '.join(HORIZONTAL)}"
        )
    footprint = region.face(Direction.DOWN)
    face = Face.of(footprint.face(firebox), firebox, BadChimney, "a firebox")
    low, high = face.span()
    run = high - low + 1
    if run < MIN_RUN:
        raise BadChimney(
            f"a firebox is the stack's run less a jamb each side, so the face it opens through "
            f"is at least {MIN_RUN} cells long, and this stack's {firebox} face runs {run}"
        )
    deep = footprint.width if face.along == "z" else footprint.length
    if deep < FIREBOX_DEPTH + 1:
        raise BadChimney(
            f"a firebox is {FIREBOX_DEPTH} cells deep with a lined back behind it, so the stack "
            f"is at least {FIREBOX_DEPTH + 1} cells deep on the axis it opens along, and this "
            f"one is {deep}"
        )
    lowest = region.min.y + 1
    highest = region.max.y - POT_CLEARANCE - FIREBOX_COURSES
    if not lowest <= hearth <= highest:
        raise BadChimney(
            f"hearth is the course you stand on, on a hearthstone one below it and under two "
            f"courses of firebox that the flue needs {POT_CLEARANCE} courses above, so on this "
            f"stack it runs from {lowest} to {highest}, and it is {hearth}"
        )
    near = face.at(low + 1, hearth)
    far = face.inside(face.at(high - 1, hearth + FIREBOX_COURSES - 1), FIREBOX_DEPTH - 1)
    return Region.corners(near, far)


def _grown(footprint: Region, amount: int, *, away_from: Direction | None) -> Region:
    grown = footprint.outset(amount, y=0)
    if away_from is None:
        return grown
    dx, _, dz = away_from.step
    low = Cell(
        footprint.min.x if dx < 0 else grown.min.x,
        footprint.min.y,
        footprint.min.z if dz < 0 else grown.min.z,
    )
    high = Cell(
        footprint.max.x if dx > 0 else grown.max.x,
        footprint.max.y,
        footprint.max.z if dz > 0 else grown.max.z,
    )
    return Region.corners(low, high)


def _step(direction: Direction) -> dict[str, int]:
    dx, dy, dz = direction.step
    return {"x": dx, "y": dy, "z": dz}


def _course(k: int) -> int:
    """How many courses below the wall's head the cell `k` cells out from the wall sits."""
    return (k - 1) // 2


def _shaped(palette: MaterialSet, role: Role, family: ShapeFamily, what: str) -> None:
    registry = default_registry()
    for state in palette.blocks(role):
        found = registry.family(state.name)
        if found is not family:
            raise BadRoof(
                f"{what} is a stair then a slab, course by course, so its {role} role is "
                f"{family} blocks, and {state.name} is a {found} block; declare {role} as a "
                f"{family}"
            )


def _oriented(materials: MaterialSet, key: str, value: str) -> MaterialSet:
    """The primary role with `key=value` written on every block of it that carries the
    property, so a post stands upright and a plate runs along the wall."""
    written = tuple(
        (_with(state, key, value), weight) for state, weight in materials.roles[Role.PRIMARY]
    )
    return MaterialSet(roles={Role.PRIMARY: written})


def _with(state: BlockState, key: str, value: str) -> BlockState:
    registry = default_registry()
    if registry.has(state.name) and key in registry.entry(state.name).properties:
        return state.with_properties(**{key: value})
    return state


def _column_order(column: Column) -> tuple[int, int]:
    return (column[1], column[0])
