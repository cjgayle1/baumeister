import pytest

from baumeister.assets import AssetCache
from baumeister.registry import Registry, default_registry

pytestmark = pytest.mark.assets

ENTITY_BLOCKSTATES = frozenset({"minecraft:item_frame", "minecraft:glow_item_frame"})
"""Blockstate files for entities, not blocks.

Item frames are entities that ship a blockstate JSON so the client can render them through the
block model pipeline. They are not in the block registry and never will be, so the cache holds
two more blockstate files than the table holds blocks.
"""


@pytest.fixture
def registry() -> Registry:
    return default_registry()


def test_every_block_in_the_table_has_a_blockstate_file(
    populated_cache: AssetCache, registry: Registry
) -> None:
    assert registry.names() - populated_cache.blockstate_names() == frozenset()


def test_the_entity_blockstates_are_really_there(populated_cache: AssetCache) -> None:
    assert populated_cache.blockstate_names() >= ENTITY_BLOCKSTATES


def test_the_table_and_the_cache_name_the_same_blocks(
    populated_cache: AssetCache, registry: Registry
) -> None:
    assert populated_cache.blockstate_names() - ENTITY_BLOCKSTATES == registry.names()
