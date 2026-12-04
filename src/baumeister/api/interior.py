"""The inside of a building: partitions, flights, climbs, and blocks that refuse to float.

Five primitives and the one rule they share. `interior_wall` divides a room, `stair_run` climbs
between two storeys, `ladder` climbs a wall, and `place` and `light` put down a single decor block
that something actually holds up. All five are free functions taking `b` first (D16) and all five
are registered, so every cell they write is attributable and none of it counts against D3's raw
ceiling. `place` is the API-native way to furnish a room (D15), which is worth something only if
it knows what a torch needs.

`stair_run` is the one this module is named for. The P2 gate house's own flight was one riser
short and read as a defect to two sealed hunters (`docs/work/p2.md`, D21): three treads across a
four-block storey left a climber facing a full block. Here the tread count is derived from the
region's height and the horizontal run is checked against it, so the mistake is not expressible.
The top tread sits in the region's top course, which is the upper floor course, and that is where
a climber steps off. The region is the flight itself and never the shaft (DP13): the primitive
writes its own region and nothing else, cuts no floor opening and carves no headroom, because a
stairwell is a hole in a floor and the floor's business.

**What holds a block up** is decided from the finalizer's shape-facts table and never from
`ShapeFamily` (DP17). The family is read off a property signature, so the shipped 26.2 registry
calls `torch`, `flower_pot`, `white_carpet` and `sea_lantern` all `ShapeFamily.FULL`: they carry no
properties. A floor rule built on the family would let a lantern stand on a torch. The facts table
is generated inside the pinned server jar and is the game's own answer, so a block this module
accepts is a block the game keeps. It is the table that is reused and not the finalizer's
neighbourhood view, which is built from the finalized working state after the blueprint has run,
while `place` has to answer during the run.

**The floor and ceiling rules are written out; only the wall rule is read off the table** (DP18).
The facts carry `sturdy` for the four horizontal faces and a `full_block` bit, and no up or down
bits. So a block holds a neighbour from below when it is a full block, a slab at `type` top or
double, stairs at `half=top`, or a family whose post is its own centre column: a fence, a wall or
a fence gate. From above, a full block, a slab at `type` bottom, stairs at `half=bottom`, a pane,
a fence or a wall, but not a fence gate: the game strips a lantern hung under one, which the probe
below caught after the first widening had let `place` allow it. From the side, when the face the
neighbour attaches to is in its `sturdy` set. The two written-out rules are hand-set for P3 and
marked as such here.

The centre-column rows were bought on the paste lane and not guessed: `tests/test_paste_support.py`
puts each decor block on each support on the real pinned server, nudges every cell so the game is
asked again whether the block can survive, and reads the world back. A lantern standing on a fence
post and one hanging under a fence are the commonest garden lamp there is and the game keeps both,
and a rule that refused them was stricter than the game. The same probe is why `dirt_path` still
holds nothing: the game strips a lantern and a torch off it, and only a carpet stays. And it is why
the gate answers the top face only: the row hung under a gate came back air.

**The support table defaults to `NONE`** (DP19). A block with no row needs nothing and is placed
without argument, because `place` must not become a wall the author fights: the failure that
matters is a lantern hanging in the air, not a barrel the API would not let them put down. The
rows cover the wall-mounted blocks by the name rule `palette.py` already uses, the lantern family
by its `hanging` property, the chains, the ladder, and the torches, campfires, pots, candles,
carpets, beds and standing signs by name. Hand-set for P3.

Order matters in `support_of` and the first match wins: the `hanging` property first, so
`lantern[hanging=true]` reads `CEILING` and a plain `lantern` reads `FLOOR`; then the wall-name
rule, so `oak_wall_hanging_sign` reads `WALL` rather than `CEILING`.

A state is written as the author wrote it and never completed, because P1 D7 records states as
written and completing them is the finalizer's job. The registry is asked to validate it first, so
an unknown block or a bad property fails with the registry's own message on the author's line.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from baumeister.api.errors import ApiError
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.api.registration import primitive
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.finalize.facts import default_facts
from baumeister.finalize.sides import Side
from baumeister.grid import AIR, Cell
from baumeister.palette import Tier, default_tiers
from baumeister.registry import ShapeFamily, default_registry

HANGING: Final = "hanging"
FACING: Final = "facing"
HALF: Final = "half"
SLAB_TYPE: Final = "type"
TRUE: Final = "true"
LIGHT_GROUP: Final = "light"
LIT_TIERS: Final = (Tier.CORE, Tier.DECOR)

WALL_PREFIX: Final = "wall_"
WALL_INFIX: Final = "_wall_"

FLOOR_NAMES: Final = frozenset(
    {
        "torch",
        "soul_torch",
        "copper_torch",
        "campfire",
        "soul_campfire",
        "flower_pot",
        "decorated_pot",
        "lectern",
        "candle",
    }
)
FLOOR_SUFFIXES: Final = ("_candle", "_bed", "_sign")
GROUND_SUFFIXES: Final = ("_carpet",)
FLOOR_PREFIXES: Final = ("potted_",)
CEILING_SUFFIXES: Final = ("_hanging_sign",)
BOTH_ENDS: Final = frozenset({"iron_chain", "copper_chain"})
WALL_NAMES: Final = frozenset({"ladder"})

ALWAYS: Final[frozenset[str]] = frozenset()
"""A family that offers the face in every state it has, because no property gates it: a fence, a
wall and a pane are a post in the centre of their own cell whatever they are connected to."""

STANDS_BELOW: Final[dict[ShapeFamily, frozenset[str]]] = {
    ShapeFamily.SLAB: frozenset({"top", "double"}),
    ShapeFamily.STAIRS: frozenset({"top"}),
    ShapeFamily.FENCE: ALWAYS,
    ShapeFamily.WALL: ALWAYS,
}
"""Hand-set for P3: which families offer a top face to stand on, and which of their states (DP18).

Widened under the paste lane and not guessed: the server keeps a lantern standing on a fence post
and on a wall.
"""

HANGS_ABOVE: Final[dict[ShapeFamily, frozenset[str]]] = {
    ShapeFamily.SLAB: frozenset({"bottom", "double"}),
    ShapeFamily.STAIRS: frozenset({"bottom"}),
    ShapeFamily.FENCE: ALWAYS,
    ShapeFamily.WALL: ALWAYS,
    ShapeFamily.PANE: ALWAYS,
}
"""Hand-set for P3: which families offer an underside to hang from, and which states (DP18).

The pane row is here and not in STANDS_BELOW because that is the direction the probe asked in: a
lantern hanging under iron bars is kept by the server, and nothing has yet stood one on top of a
pane.
"""

CENTRE_SUFFIXES: Final = ("_fence_gate",)
"""Hand-set for P3, beside STANDS_BELOW: name suffixes of blocks that hold a neighbour's centre
from below without being a full block, named where the registry's family cannot tell them apart.

A fence gate reads as `ShapeFamily.OTHER` in the shipped registry, which is the family everything
with no signature of its own lands in, so it cannot have a family row. The gate answers the top
face and nothing else: the paste lane keeps a lantern standing on one and strips one hung under
it, so `_holds_from_above` passes an empty centre rule and does not consult this table. Widened
under the paste lane rather than guessed at.
"""


class NoSupport(ApiError):
    """A block was placed where nothing would hold it up, so the game would strip it."""


class NotALight(ApiError):
    """`light` was given a block the block vocabulary does not list as a light."""


class BadRun(ApiError):
    """A flight or a climb cannot be built as asked: a bad facing, run, footprint or material."""


class NotAPartition(ApiError):
    """An interior wall was given a footprint as thick as it is long, which is a block."""


class Support(StrEnum):
    """What a block needs under, over or behind it before the game will keep it.

    `NONE` for a block that stands anywhere, `FLOOR` for one that needs a top face below it to
    stand on, `GROUND` for one that lies on anything at all, `CEILING` for one that hangs, `WALL`
    for one mounted on a sturdy face.

    `GROUND` is weaker than `FLOOR` and is the carpets: the game keeps a carpet on any block that
    is not air, including a dirt path, which offers no top face and holds no lantern. Probed on
    the pinned server rather than taken from the shape facts, which carry no such bit.
    """

    NONE = "none"
    FLOOR = "floor"
    GROUND = "ground"
    CEILING = "ceiling"
    WALL = "wall"


_ORDER: Final = (Support.FLOOR, Support.GROUND, Support.CEILING, Support.WALL)

_NEEDS: Final[dict[Support, str]] = {
    Support.FLOOR: "a block under it to stand on",
    Support.GROUND: "any block at all under it to lie on",
    Support.CEILING: "a block over it to hang from",
    Support.WALL: "a sturdy wall face behind it",
}

_WHERE: Final[dict[Support, str]] = {
    Support.FLOOR: "the cell below",
    Support.GROUND: "the cell below",
    Support.CEILING: "the cell above",
    Support.WALL: "the cell behind",
}


def support_of(block: str | BlockState) -> frozenset[Support]:
    """What kind of support would hold this block, any one of which is enough.

    The weaker of the two questions `place` asks, and the reason to read both. This one says what
    kind of thing a block needs, `{Support.FLOOR}` for a lantern and `{Support.CEILING}` for one
    written `hanging=true`. `place` asks that and then asks whether the neighbour in that
    direction actually offers it, which is the question a fence post answers yes to and a dirt
    path answers no to. So a block this says needs a floor may still be refused where you put it.

    `{Support.NONE}` for a block that needs nothing, which is the answer for anything not named
    in the table, so a full block or a slab is placed anywhere. The rules are ordered and the
    first match wins, so `lantern[hanging=true]` reads `CEILING` and a plain `lantern` reads
    `FLOOR`.
    """
    state = _state(block)
    bare = _bare(state.name)
    hanging = _hanging(state)
    if hanging is not None:
        return frozenset({Support.CEILING if hanging == TRUE else Support.FLOOR})
    if _wall_mounted(state.name):
        return frozenset({Support.WALL})
    if bare in BOTH_ENDS:
        return frozenset({Support.FLOOR, Support.CEILING})
    if bare in WALL_NAMES:
        return frozenset({Support.WALL})
    if bare.endswith(CEILING_SUFFIXES):
        return frozenset({Support.CEILING})
    if bare.endswith(GROUND_SUFFIXES):
        return frozenset({Support.GROUND})
    if bare in FLOOR_NAMES or bare.endswith(FLOOR_SUFFIXES) or bare.startswith(FLOOR_PREFIXES):
        return frozenset({Support.FLOOR})
    return frozenset({Support.NONE})


def supported(
    b: BuildContext,
    at: tuple[int, int, int],
    block: str | BlockState,
    *,
    facing: Direction | None = None,
) -> bool:
    """Whether `place` would accept this block here: the stronger half of the question,
    answered without writing. True for a block that needs nothing. A wall-mounted block with
    no facing raises `NoSupport` exactly as `place` does, because that is a missing argument
    and not a missing wall."""
    cell = Cell(*at)
    state = _oriented(_state(block), facing)
    default_registry().validate(state)
    supports = support_of(state)
    if Support.NONE in supports:
        return True
    return any(held for _, _, held in _offered(b, cell, state, supports))


@primitive
def place(
    b: BuildContext,
    at: tuple[int, int, int],
    block: str | BlockState,
    *,
    facing: Direction | None = None,
) -> Region:
    """One decor block on a support that holds it, and the way to furnish a room.

    `at` is the `(x, y, z)` to put it in, first for the same reason a region comes first
    everywhere else: where, then what. `block` is one block, a name or a name with properties,
    and never a material set: one cell, one block, no draw, so adding a chair to a room does not
    reshuffle every later random choice in the build. `facing` is written into the block's own
    `facing=` property and wins over one already in the string; it is what a wall torch, a sign
    or a ladder needs to say which wall it is on.

    A block with nothing to hold it is refused, naming the cell, the block and the cell that would
    have held it, because a furnished room the game quietly strips is worse than a refusal. A
    block that needs nothing goes down anywhere. A lantern stands on a fence post, a wall or a
    fence gate and hangs under a post or a wall, never under a gate or on a dirt path, which the
    game strips. `support_of` is the weaker half of this question asked ahead of time: it says
    what kind of support a block needs, never whether the cell you chose offers it.

    Returns the single cell as a region, so a placement chains like anything else.
    """
    return _placed(b, block, at, facing)


@primitive
def light(
    b: BuildContext,
    at: tuple[int, int, int],
    block: str | BlockState = "lantern",
    *,
    facing: Direction | None = None,
) -> Region:
    """A light-emitting block on a support that holds it.

    `at` is the `(x, y, z)` to put it in and `facing` says which wall a wall-mounted lamp is on,
    both as `place` takes them. `block` must be one of the names the block vocabulary lists under
    `light` in either tier, and defaults to `lantern`; anything else is refused with the listed
    names, because an unlit room is a lint finding and a barrel is not a lamp.

    A plain `lantern` stands on the floor and `lantern[hanging=true]` hangs from the ceiling, so
    the support it needs follows from how you wrote it. Everything `place` does about supports,
    this does too.
    """
    name = _state(block).name
    lamps = _lamps()
    if name not in lamps:
        raise NotALight(
            f"{name} is not a light: the palette tiers list {_listed(sorted(lamps))} under "
            f"light, and a room is lit by one of those; use place for anything else"
        )
    return _placed(b, block, at, facing)


@primitive
def interior_wall(
    b: BuildContext, region: Region, material: Materials, *, role: Role = Role.PRIMARY
) -> Region:
    """A partition across a room: the region filled solid, one block drawn per cell.

    A partition is longer than it is thick. A region as thick as it is long is a block, not a
    wall, and is refused, which is the one thing that makes this more than a filled box. Use it
    to divide a floor into rooms; the outside of a building is `walls`.
    """
    materials = MaterialSet.of(material)
    if min(region.width, region.length) >= max(region.width, region.length):
        raise NotAPartition(
            f"a partition is longer than it is thick, and this region is {region.width} by "
            f"{region.length} on the floor; give it a run along one horizontal axis, or fill "
            f"the box with the massing primitive that owns solid volumes"
        )
    for cell in region.cells():
        b.set_block(cell.x, cell.y, cell.z, materials.pick(b.rng, role))
    return region


@primitive
def stair_run(
    b: BuildContext,
    region: Region,
    material: Materials,
    *,
    facing: Direction,
    stringer: Materials | None = None,
) -> Region:
    """A flight between two storeys: one tread per riser, the top tread in the upper floor course.

    The region is the flight itself and never the shaft around it: its height is the number of
    treads, and its run along `facing` has to equal that height, because a flight climbs one
    block per block travelled. Set its top course to the upper floor's y, so the last tread
    replaces a floor block and that is where a climber steps off. A run that does not match the
    rise is refused with both numbers and the region size that does work, which is the mistake
    worth being unable to make: a flight one tread short leaves a climber facing a full block.

    `material` is built from stairs and anything else is refused, because a run of full blocks is
    a wall with nothing to climb. `facing` is the direction of travel going up, one of the four
    horizontal directions, and is written into every tread.

    `stringer` is what fills the mass under each tread. Left out, the set's secondary role fills
    it when the set declares one, and nothing fills it otherwise: a flight whose treads are
    stairs must not pack its own underside with more stairs, so an open flight is the right
    answer rather than a wrong one. The primitive cuts no floor opening and carves no headroom;
    a stairwell is a hole in a floor and the floor's business.
    """
    if facing not in HORIZONTAL:
        raise BadRun(
            f"a flight travels along the ground and facing is {facing}; the direction of travel "
            f"going up is one of {_listed([str(one) for one in HORIZONTAL])}"
        )
    treads = region.height
    run = region.width if facing in (Direction.EAST, Direction.WEST) else region.length
    if run != treads:
        raise BadRun(
            f"a flight climbs one tread per block of rise, so a run of {run} cannot climb a rise "
            f"of {treads}: this region is {region.size} and its run along {facing} has to equal "
            f"its height; {_worked(region, facing)} is the size that climbs this storey"
        )
    materials = MaterialSet.of(material)
    _all_stairs(materials)
    mass = _mass(materials, stringer)
    for step in range(treads):
        for cell in tread(region, facing, step).cells():
            b.set_block(
                cell.x, cell.y, cell.z, materials.pick(b.rng).with_properties(facing=str(facing))
            )
            if mass is None:
                continue
            for y in range(region.min.y, cell.y):
                b.set_block(cell.x, y, cell.z, mass.pick(b.rng))
    return region


@primitive
def ladder(
    b: BuildContext,
    region: Region,
    *,
    facing: Direction,
    block: str | BlockState = "ladder",
) -> Region:
    """A climb up a one-cell column, every rung against a wall that holds it.

    The region is one cell on x and on z and as tall as the climb. `facing` is the way the ladder
    faces, so the wall it hangs on is the cell behind it, opposite the way it points. `block` is
    what the rungs are made of and defaults to `ladder`; a vine or another climbable block goes
    here, and it is one block rather than a material set, as `place` takes one.

    The first rung with nothing behind it is refused naming that cell, because a ladder with a
    gap in it is a climb that stops.
    """
    if facing not in HORIZONTAL:
        raise BadRun(
            f"a ladder hangs on one of the four walls and facing is {facing}; it is one of "
            f"{_listed([str(one) for one in HORIZONTAL])}"
        )
    if region.width != 1 or region.length != 1:
        raise BadRun(
            f"a ladder climbs a one-cell column, and this region is {region.width} by "
            f"{region.length} on the floor; give it one cell on x and on z, and the height to "
            f"climb"
        )
    for cell in region.cells():
        _placed(b, block, cell, facing)
    return region


def _placed(
    b: BuildContext,
    block: str | BlockState,
    at: tuple[int, int, int],
    facing: Direction | None,
) -> Region:
    cell = Cell(*at)
    state = _oriented(_state(block), facing)
    default_registry().validate(state)
    supports = support_of(state)
    if Support.NONE not in supports:
        _check(b, cell, state, supports)
    b.set_block(cell.x, cell.y, cell.z, state)
    return Region(min=cell, max=cell)


def _oriented(state: BlockState, facing: Direction | None) -> BlockState:
    if facing is None:
        return state
    return state.with_properties(facing=str(facing))


def _check(b: BuildContext, cell: Cell, state: BlockState, supports: frozenset[Support]) -> None:
    offered = _offered(b, cell, state, supports)
    if any(held for _, _, held in offered):
        return
    problems = [
        f"{_WHERE[support]} at {tuple(neighbour)} holds {_found(b, neighbour)}"
        for support, neighbour, _ in offered
    ]
    raise NoSupport(
        f"nothing holds {state.name} up at {tuple(cell)}: it needs "
        f"{_listed([_NEEDS[support] for support in _ORDER if support in supports], joiner=' or ')}"
        f", and {_listed(problems, joiner=' and ')}; build the support first, or move the block "
        f"to a cell that has one"
    )


def _offered(
    b: BuildContext, cell: Cell, state: BlockState, supports: frozenset[Support]
) -> list[tuple[Support, Cell, bool]]:
    """Each support the block accepts, the neighbour that would give it, and whether it does."""
    face = state.get(FACING)
    if Support.WALL in supports and face is None:
        raise NoSupport(
            f"{state.name} hangs on a wall and nothing at {tuple(cell)} says which one; pass "
            f"facing=, the way the block faces away from the wall it is mounted on"
        )
    offered: list[tuple[Support, Cell, bool]] = []
    for support in _ORDER:
        if support not in supports:
            continue
        neighbour = _neighbour(support, cell, face)
        offered.append((support, neighbour, _holds(b, neighbour, support, face)))
    return offered


def _neighbour(support: Support, cell: Cell, face: str | None) -> Cell:
    if support in (Support.FLOOR, Support.GROUND):
        return Cell(cell.x, cell.y - 1, cell.z)
    if support is Support.CEILING:
        return Cell(cell.x, cell.y + 1, cell.z)
    step = Direction(face).opposite.step
    return Cell(cell.x + step[0], cell.y + step[1], cell.z + step[2])


def _holds(b: BuildContext, cell: Cell, support: Support, face: str | None) -> bool:
    found = b.get_block(cell.x, cell.y, cell.z)
    if found.name == AIR.name or not default_registry().has(found.name):
        return False
    complete = default_registry().complete(found)
    if support is Support.GROUND:
        return True
    if support is Support.FLOOR:
        return _holds_from_below(complete)
    if support is Support.CEILING:
        return _holds_from_above(complete)
    return _holds_from_side(complete, Direction(face))


def _holds_from_below(state: BlockState) -> bool:
    """A top face something can stand on: a full block, a top or double slab, top stairs, a
    fence, a wall or a fence gate."""
    return _offers(state, STANDS_BELOW, CENTRE_SUFFIXES)


def _holds_from_above(state: BlockState) -> bool:
    """An underside to hang from: a full block, a bottom or double slab, bottom stairs, a fence,
    a wall or a pane. The fence gate's centre rule answers the top face only, so no centre rule
    here: the server strips a lantern hung under a gate while keeping one stood on it."""
    return _offers(state, HANGS_ABOVE, ())


def _holds_from_side(state: BlockState, face: Direction) -> bool:
    """A sturdy face, read straight off the shape facts the finalizer reads."""
    return Side(face) in default_facts().of(state).sturdy


def _offers(
    state: BlockState,
    table: dict[ShapeFamily, frozenset[str]],
    centre: tuple[str, ...],
) -> bool:
    if default_facts().of(state).full_block:
        return True
    if _bare(state.name).endswith(centre):
        return True
    family = default_registry().family(state.name)
    wanted = table.get(family)
    if wanted is None:
        return False
    if not wanted:
        return True
    key = HALF if family is ShapeFamily.STAIRS else SLAB_TYPE
    return state.get(key) in wanted


def tread(region: Region, facing: Direction, step: int) -> Region:
    """The cells of one tread of a flight: course `step` up from the region's bottom, one cell
    along `facing` per step, across the whole of the other axis. What `stair_run` writes per
    course, and what a stairwell reads to find the floor over a climber's head."""
    y = region.min.y + step
    if facing in (Direction.SOUTH, Direction.NORTH):
        z = region.min.z + step if facing is Direction.SOUTH else region.max.z - step
        return Region(min=Cell(region.min.x, y, z), max=Cell(region.max.x, y, z))
    x = region.min.x + step if facing is Direction.EAST else region.max.x - step
    return Region(min=Cell(x, y, region.min.z), max=Cell(x, y, region.max.z))


def _worked(region: Region, facing: Direction) -> tuple[int, int, int]:
    if facing in (Direction.EAST, Direction.WEST):
        return (region.height, region.height, region.length)
    return (region.width, region.height, region.height)


def _all_stairs(materials: MaterialSet) -> None:
    registry = default_registry()
    for state in materials.blocks():
        family = registry.family(state.name)
        if family is not ShapeFamily.STAIRS:
            raise BadRun(
                f"a flight is built out of stairs, and {state.name} is a {family} block; a run "
                f"of full blocks is a wall with nothing to climb"
            )


def _mass(materials: MaterialSet, stringer: Materials | None) -> MaterialSet | None:
    if stringer is not None:
        return MaterialSet.of(stringer)
    if materials.declared(Role.SECONDARY):
        return MaterialSet(roles={Role.PRIMARY: materials.roles[Role.SECONDARY]})
    return None


def _lamps() -> frozenset[str]:
    groups = default_tiers().groups
    return frozenset(name for tier in LIT_TIERS for name in groups[tier].get(LIGHT_GROUP, ()))


def _hanging(state: BlockState) -> str | None:
    written = state.get(HANGING)
    if written is not None:
        return written
    registry = default_registry()
    if not registry.has(state.name):
        return None
    return registry.entry(state.name).default.get(HANGING)


def _wall_mounted(name: str) -> bool:
    bare = _bare(name)
    if not bare.startswith(WALL_PREFIX) and WALL_INFIX not in bare:
        return False
    registry = default_registry()
    return not registry.has(name) or registry.family(name) is not ShapeFamily.WALL


def _found(b: BuildContext, cell: Cell) -> str:
    found = b.get_block(cell.x, cell.y, cell.z)
    return "air" if found.name == AIR.name else str(found)


def _state(block: str | BlockState) -> BlockState:
    return block if isinstance(block, BlockState) else BlockState.parse(block)


def _bare(name: str) -> str:
    return name.rpartition(":")[2]


def _listed(values: list[str], *, joiner: str = ", ") -> str:
    return joiner.join(values)
