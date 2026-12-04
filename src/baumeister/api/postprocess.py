"""Changing what a finished shell is made of, without moving a block of it.

`replace` swaps one material for another across a region and `scatter` freckles a surface with
one. Both read a shell the blueprint has already written and rewrite the cells in place, so an
author builds the massing once and dresses it afterwards. Both are registered, so every cell they
touch stays attributable and none of it counts against D3's raw ceiling.

**"Never geometry" is enforced here and not left to the docstring** (DP24). A substitution is
refused when the two blocks' `full_block` bits differ, and refused again when neither fills its
cell and the two sit in different shape families. Two checks, because one of them alone lets a
real shape change through: the bit catches `cobblestone` to `torch`, which the family calls a
move inside `FULL` because a torch carries no properties, and the family catches `oak_stairs` to
`oak_slab`, which the bit calls a move because neither fills its cell.

The family check is asked only of blocks that do not fill their cell, because a cube is a cube
whatever family it is filed under: `ShapeFamily.OTHER` is the catch-all for a property signature
no rule recognised, so `oak_log` is `OTHER` and `cobblestone` is `FULL` and swapping one for the
other moves nothing. Reading the family as a shape for two full blocks would refuse the ordinary
swap DP25 is written around.

Air is never matched and never written, in either direction: absence is not a material, and a
verb that could clear a cell would be moving geometry by another name.

**A substitution carries the source state's properties over wherever the target accepts them**
(DP25), and a property written on the target wins. Without that,
`replace(b, roof, "oak_stairs", "stone_brick_stairs")` would reset every tread's `facing` to the
registry default and flatten the roof, which is a geometry change by any reading. A property the
target does not carry, or carries but does not accept that value for, is dropped rather than
raised on, so `oak_log[axis=y]` to `cobblestone` is an ordinary swap.

A `find` pattern is matched against the cell's state completed through the registry, so
`oak_stairs[half=bottom]` matches a tread the blueprint wrote as a bare `oak_stairs`: the question
a pattern asks is what the block actually is. What gets written back carries the author's own
properties, because P1 D7 records states as written and completing them is the finalizer's job.

`scatter` draws exactly one value from `b.rng` for every candidate cell whatever the roll says,
and one more for every cell it actually writes (DP27). Same reasoning as DP5: a build whose seed
stream depends on how the coin landed cannot be reproduced by changing the material set.
"""

from __future__ import annotations

from collections.abc import Sequence

from baumeister.api.errors import ApiError
from baumeister.api.materials import Materials, MaterialSet, Role
from baumeister.api.region import Region
from baumeister.api.registration import primitive
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.finalize.facts import default_facts
from baumeister.grid import AIR, Cell
from baumeister.registry import default_registry

Pattern = str | BlockState
Find = Pattern | Sequence[Pattern]


class NotAMaterialChange(ApiError):
    """A substitution would change a cell's shape rather than what it is made of."""


class BadChance(ApiError):
    """A scatter chance is outside the range that could freckle anything."""


@primitive
def replace(
    b: BuildContext,
    region: Region,
    find: Find,
    into: Materials,
    *,
    role: Role = Role.PRIMARY,
) -> Region:
    """Swap what placed cells are made of, never what shape they are.

    `find` is what to look for and `into` is what to draw the replacement from, a block string, a
    `BlockState` or a material set like anything else. A `find` with properties matches only the
    cells carrying them, so
    `replace(b, roof, "oak_stairs[half=bottom]", "stone_brick_stairs")` leaves the top course
    alone, and several patterns may be given as a sequence.

    The old state's properties carry over wherever the new block accepts them and the new block
    does not already name them, so a roof keeps its facings. Air is never matched and never
    written: absence is not a material. A swap that would change a cell's shape rather than its
    material is refused, so cobblestone becomes stone bricks and never a torch.
    """
    materials = MaterialSet.of(into)
    wanted = patterns(find)
    for cell in region.cells():
        found = b.get_block(cell.x, cell.y, cell.z)
        if not matches(found, wanted):
            continue
        _written(b, cell, found, materials.pick(b.rng, role))
    return region


@primitive
def scatter(
    b: BuildContext,
    region: Region,
    material: Materials,
    *,
    chance: float,
    find: Find | None = None,
    role: Role = Role.PRIMARY,
) -> Region:
    """Freckle a finished surface: each matching placed cell, with `chance`, becomes a draw from
    `material`. Geometry is untouched, the same way `replace` leaves it untouched.

    `chance` is the share of matching cells to freckle, above 0 and up to 1, so 0.15 speckles
    about one cell in seven and 1 rewrites every one of them. `find` narrows what counts as a
    candidate, as it does on `replace`; left out, every placed cell in the region is one.

    Exactly one value is drawn from the build's generator for every candidate whatever the roll
    says, so the same seed freckles the same cells however the material set is written.

    **A substitution that would change a cell's shape is refused**, as on `replace`, and it is a
    refusal you will hit: weathering is where you reach for a mossy lump in a stair cell. A stair
    cannot become a full block, and `dirt_path` cannot become `gravel`, because a dirt path is a
    full block that does not fill its cell, which the block list cannot tell you. Mix a worn
    surface at build time in a weighted set, and freckle only what keeps its shape.
    """
    if not 0 < chance <= 1:
        raise BadChance(
            f"a scatter chance is a share of the candidate cells, so it runs above 0 and up to "
            f"1, and this one is {chance}; 1 freckles every matching cell and 0 would freckle "
            f"none, which is the call left out"
        )
    materials = MaterialSet.of(material)
    wanted = None if find is None else patterns(find)
    for cell in region.cells():
        found = b.get_block(cell.x, cell.y, cell.z)
        if found.name == AIR.name:
            continue
        if wanted is not None and not matches(found, wanted):
            continue
        if b.rng.random() >= chance:
            continue
        _written(b, cell, found, materials.pick(b.rng, role))
    return region


def _written(b: BuildContext, cell: Cell, found: BlockState, drawn: BlockState) -> None:
    state = carried(found, drawn)
    same_shape(cell, found, state)
    b.set_block(cell.x, cell.y, cell.z, state)


def patterns(find: Find) -> tuple[BlockState, ...]:
    listed = [find] if isinstance(find, str | BlockState) else list(find)
    return tuple(_state(one) for one in listed)


def matches(found: BlockState, wanted: tuple[BlockState, ...]) -> bool:
    if found.name == AIR.name:
        return False
    named = [pattern for pattern in wanted if pattern.name == found.name]
    if not named:
        return False
    if not any(pattern.properties for pattern in named):
        return True
    complete = default_registry().complete(found)
    return any(
        all(complete.get(key) == value for key, value in pattern.properties) for pattern in named
    )


def carried(found: BlockState, drawn: BlockState) -> BlockState:
    if drawn.name == AIR.name:
        raise NotAMaterialChange(
            f"replacing {found.name} with air would clear the cell rather than change what it "
            f"is made of; scatter and replace never move geometry, so carve with the raw verbs"
        )
    accepted = default_registry().entry(drawn.name).properties
    kept = {key: value for key, value in found.properties if value in accepted.get(key, ())}
    kept.update(drawn.as_dict())
    return BlockState(name=drawn.name, properties=tuple(kept.items()))


def same_shape(cell: Cell, found: BlockState, state: BlockState) -> None:
    registry = default_registry()
    was, becomes = registry.family(found.name), registry.family(state.name)
    facts = default_facts()
    solid = facts.of(registry.complete(found)).full_block
    stays = facts.of(registry.complete(state)).full_block
    if solid is stays and (solid or was is becomes):
        return
    raise NotAMaterialChange(
        f"replacing {found.name} with {state.name} at {tuple(cell)} would change the shape "
        f"there, not the material: {found.name} is a {was} block that "
        f"{'fills' if solid else 'does not fill'} its cell and {state.name} is a {becomes} "
        f"block that {'fills' if stays else 'does not fill'} its cell; scatter and replace "
        f"change what a cell is made of and never what it is"
    )


def _state(block: Pattern) -> BlockState:
    return block if isinstance(block, BlockState) else BlockState.parse(block)
