"""One arithmetic for turning a block: which properties it carries, and a role written with one.

A log lintel laying its grain along an opening and a log jamb standing upright are the same
question asked twice, and the answer depends on the registry's property table: `axis` is written
to a log and not to a stone brick, `type=top` to a slab and not to a full block. Both the dressed
opening and the plain doorway ask it, so it is stated once here rather than copied into each.

Deliberately not in `api/materials.py`. That module's whole promise is that a `MaterialSet`
parses block-state syntax and never consults the registry, so a bad block name fails on the
author's own line at the verb that writes it, and `tests/test_api_materials.py` holds it to that.
This is the registry-reading half, and it is a function over a set rather than a method on one.

Nothing here is exported on `baumeister.api`: an author writes orientation into a block string,
and this is what a primitive uses to write the orientation it owns.
"""

from __future__ import annotations

from baumeister.api.materials import FALLBACK, MaterialSet, Role
from baumeister.block import BlockState
from baumeister.registry import default_registry


def carries(name: str) -> frozenset[str]:
    """Every property that block carries, and nothing at all for one the drop never heard of.

    A name is not validated here, because the verb that writes the cell already validates it and
    says where: a name this cannot answer for is a name that fails on the author's own line.
    """
    registry = default_registry()
    if not registry.has(name):
        return frozenset()
    return frozenset(registry.entry(name).properties)


def oriented(materials: MaterialSet, role: Role, key: str, value: str) -> MaterialSet:
    """One role of the set as a set of its own, with `key=value` written on every block of it
    that carries the property, so a primitive drawing from it writes the orientation.

    The weights are kept, so a mottled role still mottles after it has been turned.
    """
    written = tuple(
        (state.with_properties(**{key: value}) if key in carries(state.name) else state, weight)
        for state, weight in _answering(materials, role)
    )
    return MaterialSet(roles={Role.PRIMARY: written})


def _answering(materials: MaterialSet, role: Role) -> tuple[tuple[BlockState, float], ...]:
    current = role
    while not materials.declared(current):
        current = FALLBACK[current]
    return tuple(materials.roles[current])
