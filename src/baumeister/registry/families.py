"""Which geometric family a block belongs to, read off its property signature (ADR-023).

The finalizer in step 7 recomputes connection states, wall posts, stair shapes and door hinges,
and it decides what to recompute from the family. So a misclassification here is a wrong block
in a build, not a cosmetic label.

The rules match on the values a property accepts, never on the property name alone. `shape` also
lives on rails, `type` also lives on chests, and boolean sides also live on vines, tripwire and
mushroom blocks; matching on names alone puts 27 blocks of 26.2 in the wrong family. The one
place a name decides anything is the pane-versus-fence split, where the two signatures are
identical and D3 rules the name the discriminator.
"""

from collections.abc import Mapping, Sequence
from enum import StrEnum
from types import MappingProxyType
from typing import Final

COMMON: Final = frozenset({"waterlogged"})
SIDES: Final = ("north", "south", "east", "west")
STAIR_SHAPES: Final = frozenset(
    {"straight", "inner_left", "inner_right", "outer_left", "outer_right"}
)
SLAB_TYPES: Final = frozenset({"top", "bottom", "double"})
WALL_SIDES: Final = frozenset({"none", "low", "tall"})
HALVES: Final = frozenset({"top", "bottom"})
BOOLEAN: Final = frozenset({"true", "false"})
PANE_SUFFIXES: Final = ("_pane", "_bars")


class ShapeFamily(StrEnum):
    FULL = "full"
    STAIRS = "stairs"
    SLAB = "slab"
    FENCE = "fence"
    WALL = "wall"
    PANE = "pane"
    DOOR = "door"
    TRAPDOOR = "trapdoor"
    OTHER = "other"


FINALIZER_OWNED: Final[Mapping[ShapeFamily, frozenset[str]]] = MappingProxyType(
    {
        ShapeFamily.FENCE: frozenset(SIDES),
        ShapeFamily.PANE: frozenset(SIDES),
        ShapeFamily.WALL: frozenset({*SIDES, "up"}),
        ShapeFamily.STAIRS: frozenset({"shape"}),
        ShapeFamily.DOOR: frozenset({"hinge"}),
    }
)


def owned_properties(family: ShapeFamily) -> frozenset[str]:
    """The properties the finalizer recomputes for a family and overrides whatever the blueprint
    wrote (D7). Empty for every family it leaves alone.

    The paste fixture strips exactly these before `/setblock` so the game computes them too;
    that is what makes T2 an oracle, so this is the only copy.
    """
    return FINALIZER_OWNED.get(family, frozenset())


def family_of(name: str, properties: Mapping[str, Sequence[str]]) -> ShapeFamily:
    """The family of a block, from its namespaced name and its property signature.

    The signature is the property-to-allowed-values mapping the data generator's report carries
    and the committed table repeats, so the generator and the table's self-check ask this the
    same question. Ordered; the first rule that matches wins.
    """
    if _accepts(properties, "shape", STAIR_SHAPES):
        return ShapeFamily.STAIRS
    if _accepts(properties, "type", SLAB_TYPES):
        return ShapeFamily.SLAB
    if "hinge" in properties and "half" in properties:
        return ShapeFamily.DOOR
    if "up" in properties and all(_accepts(properties, side, WALL_SIDES) for side in SIDES):
        return ShapeFamily.WALL
    if _connects(properties):
        if _bare(name).endswith(PANE_SUFFIXES):
            return ShapeFamily.PANE
        return ShapeFamily.FENCE
    if "open" in properties and "hinge" not in properties and _accepts(properties, "half", HALVES):
        return ShapeFamily.TRAPDOOR
    if not set(properties) - COMMON:
        return ShapeFamily.FULL
    return ShapeFamily.OTHER


def _accepts(properties: Mapping[str, Sequence[str]], key: str, values: frozenset[str]) -> bool:
    found = properties.get(key)
    return found is not None and frozenset(found) == values


def _connects(properties: Mapping[str, Sequence[str]]) -> bool:
    if set(properties) - set(SIDES) - COMMON:
        return False
    return all(_accepts(properties, side, BOOLEAN) for side in SIDES)


def _bare(name: str) -> str:
    return name.rpartition(":")[2]
