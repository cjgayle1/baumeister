"""Every block the palette tiers name, one to a cell, so one render says which cannot be drawn.

D9 rules that a block with no drawable model comes out a solid magenta cube and is listed in
`views.json` under `unrendered`. Nothing had ever exercised that: the other fixtures use seven and
eight materials between them. This sheet puts every name the tiers hold in front of the renderer
at once, so the `unrendered` list that comes back is the whole answer for the vocabulary rather
than a sample of it.

How to read it. Tier order then file order, row major from the north-west corner: the core tier
first (masonry, wood, plaster, glazing, stairs, slabs, walls, fences, doors, trapdoors, ground,
light), then the decor tier (light, hanging, signs, banners, variants, furniture, garden,
materials). COLUMNS subjects to a row, one subject to a tile, each on its own pedestal.

The tiers are read at build time rather than copied here, so a name added to `tiers.toml` lands on
the sheet with no edit to this file and the sheet grows when the vocabulary does.

Three families need more than a bare name, and each is a rule rather than a list so that stays
true:

- A block whose completed state is `face=wall` stands on its pedestal as `face=floor` instead of
  hanging off nothing.
- A block that mounts on the side of another (the name carries `wall_`) gets a backing block one
  cell north and faces south, so it hangs on something and the camera sees its front.
- A block whose sides all come back `false` and which the finalizer does not own (`vine`,
  `glow_lichen`) is written `north=true` against the same backing block. That one is not cosmetic:
  a bare vine draws nothing for a state reason, and it would reach the `unrendered` list as a
  false positive and corrupt the evidence.

Doors get both halves, because `finalize` refuses a lone one.

Nothing here reads `b.rng`: the same sheet comes out at every seed.
"""

from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.palette import LISTED, default_tiers
from baumeister.registry import Registry, ShapeFamily, default_registry

API_VERSION = 1

PITCH = 3
"""Cells between one subject and the next. Three, not two: a wall-mounted block needs a backing
block one cell north of it, and at a pitch of two that backing would touch the tile behind. One
air cell between every tile and its neighbour is the property that makes the sheet legible, since
a fence that touches a fence is a different shape and the sheet stops being one block per cell."""

COLUMNS = 16
GROUND = "smooth_stone"
"""Pedestals and backing blocks. A core tier name, so the sheet's material count is exactly the
number of names the tiers hold and the histogram answers "how wide is the vocabulary" honestly."""

WALL_MOUNTED = "wall_"
"""What a name that hangs on the side of another carries, as `palette.py` spells it too.

A name that ends in `_wall` is a wall block and stands on the ground; only the infix and the
prefix mark a mounted one."""

SIDES = ("north", "south", "east", "west")


def subjects() -> tuple[str, ...]:
    """Every core and decor name, tier order then file order.

    Read at build time, so a name added to `tiers.toml` lands on the sheet with no edit here.
    """
    tiers = default_tiers()
    return tuple(name for tier in LISTED for names in tiers.groups[tier].values() for name in names)


def build(b: BuildContext) -> None:
    registry = default_registry()
    for index, name in enumerate(subjects()):
        _tile(b, registry, (index % COLUMNS) * PITCH, (index // COLUMNS) * PITCH, name)


def _tile(b: BuildContext, registry: Registry, x: int, z: int, name: str) -> None:
    b.set_block(x, 0, z, GROUND)
    default = registry.complete(BlockState(name=name))
    if default.get("face") == "wall":
        b.set_block(x, 1, z, f"{name}[face=floor]")
    elif WALL_MOUNTED in _bare(name):
        _backing(b, x, z)
        b.set_block(x, 1, z, f"{name}[facing=south]")
    elif _draws_nothing(registry, name, default):
        _backing(b, x, z)
        b.set_block(x, 1, z, f"{name}[north=true]")
    elif registry.family(name) is ShapeFamily.DOOR:
        b.set_block(x, 1, z, f"{name}[half=lower]")
        b.set_block(x, 2, z, f"{name}[half=upper]")
    else:
        b.set_block(x, 1, z, name)


def _backing(b: BuildContext, x: int, z: int) -> None:
    """The block a mounted subject hangs on, one cell north of it, on a pedestal of its own."""
    b.set_block(x, 0, z - 1, GROUND)
    b.set_block(x, 1, z - 1, GROUND)


def _draws_nothing(registry: Registry, name: str, default: BlockState) -> bool:
    """Whether the block's own default state draws no geometry at all.

    Every side false on a block the finalizer does not own is a vine or a lichen attached to
    nothing. A fence or a pane reads the same way at rest, and those the finalizer completes from
    their neighbours, so the family is what separates the two.
    """
    if registry.family(name) is not ShapeFamily.OTHER:
        return False
    return all(default.get(side) == "false" for side in SIDES)


def _bare(name: str) -> str:
    return name.rpartition(":")[2]
