"""Which of a block's properties say which way it points, and the block reduced to them.

One table and one function. The table is the whole judgement call, so it is data rather than
branches, and it is modelled on `registry/families.py`: match on the values a property accepts,
never on the property name alone. `half` is a stair's top or bottom and also a door's upper or
lower; `type` is a slab's bottom, double or top and also a chest's single, left or right. Only
the value tells the two apart, and across the vocabulary the two value sets are disjoint, so the
value on the state decides and no lookup is needed.

Nothing here asks the registry, which is the point of it sitting in `views/`. An answer about a
`final.schem` holding a block this drop has never heard of degrades to "no orientation shown"
rather than raising, and `views/` and `query/` stay free of the block table.

What is left out is reasoned rather than forgotten. `shape` and `hinge` are the finalizer's
(`registry/families.py`), so a blueprint cannot get them wrong; `open`, `rotation`, `lit`,
`powered` and `waterlogged` are postures and settings, not orientations.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from baumeister.block import BlockState

ORIENTING: Final[Mapping[str, frozenset[str] | None]] = MappingProxyType(
    {
        "facing": None,
        "axis": None,
        "face": None,
        "half": frozenset({"bottom", "top"}),
        "type": frozenset({"bottom", "double", "top"}),
    }
)
"""The properties that say which way a block points, and for the two ambiguous names, the values.

`None` means every value of that property qualifies. A value set means only those do: a door's
`half=upper` and a chest's `type=left` are not orientations and never reach a key.
"""

ORIENTATION_LABEL: Final = ", ".join(ORIENTING)
"""The properties a legend header names, in the table's own order, never a second list."""


def shown_state(state: BlockState) -> str:
    """The block reduced to the properties that say which way it points, as block-state text.

    `minecraft:spruce_stairs[facing=north,half=bottom]` for a stair,
    `minecraft:oak_planks` for anything carrying none of them. The same syntax `query block`
    prints and a blueprint author types, so a legend row can be pasted back into a blueprint.
    """
    kept = tuple(pair for pair in state.properties if _orients(*pair))
    if not kept:
        return state.name
    return str(BlockState(name=state.name, properties=kept))


def _orients(key: str, value: str) -> bool:
    if key not in ORIENTING:
        return False
    allowed = ORIENTING[key]
    return allowed is None or value in allowed
