import pytest

from baumeister.assets import AssetCache, AssetCounts
from baumeister.drop import (
    EXPECTED_BLOCK_MODELS,
    EXPECTED_BLOCK_TEXTURES,
    EXPECTED_BLOCKSTATES,
    EXPECTED_COLORMAPS,
    EXPECTED_ENTITY_TEXTURES,
)

pytestmark = pytest.mark.assets

COLORMAP_FILES = frozenset({"grass.png", "foliage.png", "dry_foliage.png"})

BELL_BODY = ("bell", "bell_body.png")
"""The one entity sprite a block in the vocabulary asks for and this drop ships."""

LEGACY_SHEETS = (
    ("bed", "white.png"),
    ("bed", "red.png"),
    ("bed", "blue.png"),
    ("signs", "oak.png"),
    ("signs", "spruce.png"),
    ("signs", "dark_oak.png"),
    ("signs", "hanging", "oak.png"),
    ("signs", "hanging", "spruce.png"),
    ("signs", "hanging", "dark_oak.png"),
)
"""The nine sheets deepslate's block-entity renderers reach for and this drop does not ship.

Stated by name so a drop that starts shipping them fails a cheap test here, rather than turning
the blank tiles the renderer draws for them into a silent change in a picture nobody re-reads.
"""


def test_the_cache_holds_the_pinned_counts(populated_cache: AssetCache) -> None:
    assert populated_cache.counts() == AssetCounts(
        blockstates=EXPECTED_BLOCKSTATES,
        block_models=EXPECTED_BLOCK_MODELS,
        block_textures=EXPECTED_BLOCK_TEXTURES,
        colormaps=EXPECTED_COLORMAPS,
        entity_textures=EXPECTED_ENTITY_TEXTURES,
    )


def test_the_colormaps_are_there_by_name(populated_cache: AssetCache) -> None:
    found = {path.name for path in populated_cache.colormaps_dir.iterdir() if path.is_file()}
    assert found == COLORMAP_FILES
    assert len(found) == EXPECTED_COLORMAPS


def test_the_bells_body_is_there_in_its_subdirectory(populated_cache: AssetCache) -> None:
    assert populated_cache.entity_textures_dir.joinpath(*BELL_BODY).is_file()


@pytest.mark.parametrize("sheet", LEGACY_SHEETS, ids=lambda sheet: "/".join(sheet))
def test_the_legacy_bed_and_sign_sheets_are_not_in_this_drop(
    populated_cache: AssetCache, sheet: tuple[str, ...]
) -> None:
    path = populated_cache.entity_textures_dir.joinpath(*sheet)

    assert not path.exists(), (
        f"{path} is in drop 26.2 after all; the renderer draws that sprite as nothing "
        f"(BLANK_SPRITE in renderer/src/resources.ts) and should now place it instead"
    )


def test_every_blockstate_name_is_namespaced(populated_cache: AssetCache) -> None:
    names = populated_cache.blockstate_names()

    assert len(names) == EXPECTED_BLOCKSTATES
    assert all(name.startswith("minecraft:") for name in names)
    assert "minecraft:oak_stairs" in names
