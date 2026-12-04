"""What the style loader guarantees, on the shipped file and on broken copies of it.

The shipped file is the positive case and the one the owner edits at review, so every rule the
file has to keep is a test here: every part answers every role with blocks the drop and the tiers
know, the roof tables declare a fill and a ridge of the right families, the never-list names
nothing a table draws, every technique resolves, every prose key is written. The refusals are run
on temp copies of the shipped file with one line changed, and each asserts the message names the
path, the key and the fix, in the voice `tests/test_palette.py` holds the tier loader to.
"""

from collections.abc import Callable
from importlib import resources
from pathlib import Path
from typing import Final

import pytest

import baumeister.api as api
from baumeister.api.materials import MaterialSet, Role
from baumeister.block import BlockState
from baumeister.palette import LISTED, PaletteTiers, default_tiers
from baumeister.registry import Registry, ShapeFamily, default_registry
from baumeister.style import (
    DEFAULT_STYLE,
    PROSE_KEYS,
    RUBRIC_LINES,
    STYLES_PATH,
    Part,
    Style,
    StyleInvalid,
    default_style,
    load_style,
)

EM_DASH: Final = "\u2014"
STONE: Final = "stone"
FIRST_TIMBER: Final = BlockState("spruce_stairs")
FIRST_STONE: Final = BlockState("mossy_cobblestone_stairs")

Mutation = Callable[[str, str], Path]


@pytest.fixture(scope="module")
def registry() -> Registry:
    return default_registry()


@pytest.fixture(scope="module")
def tiers() -> PaletteTiers:
    return default_tiers()


@pytest.fixture(scope="module")
def style() -> Style:
    return default_style()


def shipped_text() -> str:
    return (
        resources.files("baumeister")
        .joinpath(*STYLES_PATH, f"{DEFAULT_STYLE}.toml")
        .read_text("utf-8")
    )


@pytest.fixture
def mutated(tmp_path: Path) -> Mutation:
    """The shipped file with one line changed, written under the shipped name."""

    def write(old: str, new: str) -> Path:
        text = shipped_text()
        assert old in text, f"the shipped file no longer contains {old!r}"
        path = tmp_path / f"{DEFAULT_STYLE}.toml"
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return path

    return write


def refusal(registry: Registry, tiers: PaletteTiers, path: Path) -> str:
    with pytest.raises(StyleInvalid) as raised:
        load_style(DEFAULT_STYLE, registry, tiers, path=path)
    message = str(raised.value)
    assert str(path) in message
    return message


def test_the_shipped_style_loads_with_every_part_and_the_stone_roof(style: Style) -> None:
    assert style.name == DEFAULT_STYLE
    assert set(style.parts) == set(Part)
    assert set(style.alternates[Part.ROOF]) == {STONE}


def test_the_default_style_is_loaded_once(style: Style) -> None:
    assert default_style() is style


@pytest.mark.parametrize("role", list(Role), ids=str)
@pytest.mark.parametrize("part", list(Part), ids=str)
def test_every_part_answers_every_role_with_blocks_the_drop_and_the_tiers_know(
    style: Style, registry: Registry, tiers: PaletteTiers, part: Part, role: Role
) -> None:
    """The work order's property test: a `MaterialSet` loads by style and part, and every
    role of it names blocks the engine can place and lint will not flag."""
    blocks = style.materials(part).blocks(role)

    assert blocks
    for state in blocks:
        assert registry.has(state.name)
        assert tiers.tier(state.name) in LISTED


def test_every_alternate_answers_every_role_the_same_way(
    style: Style, registry: Registry, tiers: PaletteTiers
) -> None:
    for part, offered in style.alternates.items():
        for alternate in offered:
            for role in Role:
                blocks = style.materials(part, alternate=alternate).blocks(role)
                assert blocks
                for state in blocks:
                    assert registry.has(state.name)
                    assert tiers.tier(state.name) in LISTED


def test_the_default_roof_is_timber_and_the_alternate_is_stone(style: Style) -> None:
    assert style.materials(Part.ROOF).blocks()[0] == FIRST_TIMBER
    assert style.materials(Part.ROOF, alternate=STONE).blocks()[0] == FIRST_STONE


@pytest.mark.parametrize("alternate", [None, STONE])
def test_every_roof_table_fills_with_full_blocks_and_ridges_with_a_full_block_or_a_slab(
    style: Style, registry: Registry, alternate: str | None
) -> None:
    roof = style.materials(Part.ROOF, alternate=alternate)

    assert roof.declared(Role.SECONDARY) and roof.declared(Role.TRIM)
    for state in roof.blocks(Role.SECONDARY):
        assert registry.family(state.name) is ShapeFamily.FULL
    for state in roof.blocks(Role.TRIM):
        assert registry.family(state.name) in (ShapeFamily.FULL, ShapeFamily.SLAB)


def test_the_never_list_is_in_the_registry_and_disjoint_from_what_the_style_draws(
    style: Style, registry: Registry
) -> None:
    assert style.never
    assert all(registry.has(name) for name in style.never)
    assert not style.never & style.blocks()


def test_every_technique_resolves_and_the_rubric_lines_come_in_order(style: Style) -> None:
    assert tuple(style.techniques) == tuple(
        line for line in RUBRIC_LINES if line in style.techniques
    )
    for names in style.techniques.values():
        assert names
        for name in names:
            assert api.entry(name).name == name


def test_the_prose_holds_exactly_the_fixed_keys_and_no_em_dash(style: Style) -> None:
    assert set(style.prose) == PROSE_KEYS
    for key, text in style.prose.items():
        assert text.strip(), key
        assert EM_DASH not in text, key


def test_the_proportions_are_the_cottage_numbers(style: Style) -> None:
    assert style.proportions.storey_courses >= 4
    assert style.proportions.pitch == 1
    assert 0 <= style.proportions.overhang <= 2
    assert (style.proportions.window_width, style.proportions.window_height) == (1, 2)


def test_an_unknown_alternate_is_refused_naming_the_ones_that_exist(style: Style) -> None:
    with pytest.raises(StyleInvalid) as raised:
        style.materials(Part.ROOF, alternate="thatch")

    assert "thatch" in str(raised.value)
    assert STONE in str(raised.value)
    with pytest.raises(StyleInvalid) as none:
        style.materials(Part.WALL, alternate=STONE)
    assert "none" in str(none.value)


def test_a_state_survives_the_round_trip(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    path = mutated(
        "accent = { podzol = 2, rooted_dirt = 1, moss_block = 1 }",
        'accent = { "oak_leaves[persistent=true]" = 1 }',
    )

    loaded = load_style(DEFAULT_STYLE, registry, tiers, path=path)

    accent = loaded.materials(Part.GROUND).blocks(Role.ACCENT)
    assert accent == (BlockState.parse("oak_leaves[persistent=true]"),)
    assert "minecraft:oak_leaves" in loaded.blocks()


def test_a_bare_block_role_and_a_weighted_role_of_one_are_the_same_set(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    path = mutated('accent = "cracked_stone_bricks"', "accent = { cracked_stone_bricks = 1 }")

    loaded = load_style(DEFAULT_STYLE, registry, tiers, path=path)

    assert loaded.materials(Part.WALL) == default_style().materials(Part.WALL)
    assert isinstance(loaded.materials(Part.WALL), MaterialSet)


def test_a_block_the_drop_lacks_is_refused_with_the_registry_suggestion(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry,
        tiers,
        mutated('accent = "cracked_stone_bricks"', 'accent = "cracked_stone_brick"'),
    )

    assert "parts.wall.accent" in message
    assert "cracked_stone_brick" in message
    assert "did you mean" in message


def test_a_block_in_no_tier_is_refused_naming_the_tier_file(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated('accent = "packed_mud"', 'accent = "mycelium"'))

    assert "parts.floor.accent" in message
    assert "mycelium" in message
    assert "tiers.toml" in message


def test_an_unknown_property_is_refused_with_the_registry_message(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry,
        tiers,
        mutated(
            'accent = "moss_block"\n\n[alternates', 'accent = "moss_block[wet=true]"\n\n[alternates'
        ),
    )

    assert "parts.roof.accent" in message
    assert "has no property wet" in message


def test_a_leaf_without_persistent_is_refused_naming_the_state_to_write(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry, tiers, mutated("accent = { podzol = 2", "accent = { oak_leaves = 2")
    )

    assert "parts.ground.accent" in message
    assert "oak_leaves[persistent=true]" in message


def test_a_roof_with_a_stair_ridge_is_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry,
        tiers,
        mutated('trim = "dark_oak_slab"\n# weather', 'trim = "dark_oak_stairs"\n# weather'),
    )

    assert "parts.roof.trim" in message
    assert "stairs" in message
    assert "full, slab" in message


def test_a_roof_with_no_secondary_is_refused_naming_the_fill(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry, tiers, mutated("secondary = { spruce_planks = 3, dark_oak_planks = 1 }\n", "")
    )

    assert "parts.roof" in message
    assert "secondary" in message
    assert "pitch 2" in message


def test_an_alternate_roof_with_a_stair_fill_is_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry,
        tiers,
        mutated(
            "secondary = { mossy_cobblestone = 2, cobblestone = 1 }",
            "secondary = { mossy_cobblestone = 2, cobblestone_slab = 1 }",
        ),
    )

    assert "alternates.roof.stone.secondary" in message
    assert "cobblestone_slab" in message


def test_a_never_name_a_part_draws_is_refused_naming_both(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(
        registry, tiers, mutated('"smooth_stone",\n]', '"smooth_stone", "dark_oak_log",\n]')
    )

    assert "parts.frame" in message
    assert "dark_oak_log" in message
    assert "never" in message


def test_a_missing_part_is_refused_naming_it(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated("[parts.plinth]", "[parts.base]"))

    assert "missing plinth" in message
    assert "unexpected base" in message


def test_an_unexpected_top_level_key_is_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated("schema = 1\n", 'schema = 1\nauthor = "me"\n'))

    assert "top-level keys" in message
    assert "unexpected author" in message


def test_a_wrong_schema_is_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated("schema = 1\n", "schema = 2\n"))

    assert "schema is 2" in message
    assert "schema 1" in message


def test_a_name_that_is_not_the_file_stem_is_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated('name = "rustic-medieval"', 'name = "rustic"'))

    assert "name = 'rustic-medieval'" in message


def test_a_zero_weight_is_refused_naming_the_block(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated("cobblestone = 10,", "cobblestone = 0,"))

    assert "parts.wall.primary" in message
    assert "cobblestone at 0" in message
    assert "left out" in message


def test_an_unknown_technique_is_refused_with_the_catalog_suggestion(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated('"roof_trim", "dormer"', '"roof_trims", "dormer"'))

    assert "techniques.roof" in message
    assert "roof_trims" in message
    assert "did you mean" in message


def test_rubric_lines_out_of_order_are_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    massing = 'massing = ["lean_to", "chimney", "dormer"]\n'
    depth = 'depth = ["plinth", "quoins", "wall_relief", "weather"]\n'
    path = mutated(massing + depth, depth + massing)
    message = refusal(registry, tiers, path)

    assert "rubric's order" in message
    assert "massing, depth" in message


def test_a_missing_prose_key_is_refused(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated('weathering = """', 'ageing = """'))

    assert "prose holds exactly" in message
    assert "missing weathering" in message
    assert "unexpected ageing" in message


def test_a_proportion_out_of_range_is_refused_with_its_range(
    mutated: Mutation, registry: Registry, tiers: PaletteTiers
) -> None:
    message = refusal(registry, tiers, mutated("overhang = 1", "overhang = 3"))

    assert "proportions.overhang is 3" in message
    assert "0 to 2" in message


def test_a_missing_file_is_refused_by_name() -> None:
    with pytest.raises(StyleInvalid) as raised:
        load_style("gothic", default_registry(), default_tiers())

    assert "data/styles/gothic.toml" in str(raised.value)
