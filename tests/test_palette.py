from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from baumeister.palette import (
    LIGHT_GROUP,
    LISTED,
    PaletteTiers,
    PaletteTiersInvalid,
    Tier,
    default_tiers,
    load_tiers,
)
from baumeister.registry import Registry, ShapeFamily, default_registry

CORE_SIZE = range(60, 81)
DECOR_SIZE = range(100, 201)

Groups = Mapping[str, Sequence[str]]

VALID_CORE: Groups = {"masonry": ["stone", "cobblestone"], "light": ["lantern"]}
VALID_DECOR: Groups = {"furniture": ["bell", "barrel"]}


@pytest.fixture(scope="module")
def registry() -> Registry:
    return default_registry()


@pytest.fixture(scope="module")
def tiers() -> PaletteTiers:
    return default_tiers()


def tier_file(
    tmp_path: Path,
    core: Groups | None = VALID_CORE,
    decor: Groups | None = VALID_DECOR,
    *,
    schema: str = "2",
    extra: str = "",
    render: str | None = "unrendered = []",
) -> Path:
    lines = [f"schema = {schema}", extra]
    if render is not None:
        lines += ["[render]", render]
    for tier, groups in (("core", core), ("decor", decor)):
        if groups is None:
            continue
        lines.append(f"[{tier}]")
        for group, names in groups.items():
            lines.append(f"{group} = [{', '.join(f'"{name}"' for name in names)}]")
    path = tmp_path / "tiers.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def refusal(registry: Registry, path: Path) -> str:
    with pytest.raises(PaletteTiersInvalid) as raised:
        load_tiers(registry, path=path)
    return str(raised.value)


def test_the_shipped_tiers_load_within_their_sizes(tiers: PaletteTiers) -> None:
    core = tiers.names(Tier.CORE)
    decor = tiers.names(Tier.DECOR)

    assert len(core) in CORE_SIZE
    assert len(decor) in DECOR_SIZE
    assert not core & decor


def test_the_default_tiers_are_loaded_once(tiers: PaletteTiers) -> None:
    assert default_tiers() is tiers


def test_the_core_covers_every_shape_family(tiers: PaletteTiers, registry: Registry) -> None:
    families = {registry.family(name) for name in tiers.names(Tier.CORE)}

    assert families == set(ShapeFamily)


def test_tier_answers_for_listed_and_unlisted_blocks(tiers: PaletteTiers) -> None:
    assert tiers.tier("lantern") is Tier.CORE
    assert tiers.tier("minecraft:oak_stairs") is Tier.CORE
    assert tiers.tier("bell") is Tier.DECOR
    assert tiers.tier("command_block") is Tier.OFF


@pytest.mark.parametrize("name", ["lantern", "bell", "command_block"])
def test_a_bare_and_a_namespaced_name_share_a_tier(tiers: PaletteTiers, name: str) -> None:
    assert tiers.tier(name) is tiers.tier(f"minecraft:{name}")


def test_the_lights_are_the_light_group_of_both_listed_tiers(tiers: PaletteTiers) -> None:
    """D17's "is this a light": the tier file's answer, because no other source has one."""
    lights = tiers.lights()

    assert lights == frozenset(name for tier in LISTED for name in tiers.groups[tier][LIGHT_GROUP])
    assert "minecraft:lantern" in lights
    assert "minecraft:soul_lantern" in lights
    assert "minecraft:cobblestone" not in lights
    assert lights <= tiers.names(Tier.CORE) | tiers.names(Tier.DECOR)


def test_a_tier_that_lists_no_light_contributes_none(registry: Registry, tmp_path: Path) -> None:
    loaded = load_tiers(registry, path=tier_file(tmp_path))

    assert loaded.lights() == frozenset({"minecraft:lantern"})


def test_a_file_with_no_light_group_at_all_has_no_lights(
    registry: Registry, tmp_path: Path
) -> None:
    path = tier_file(tmp_path, core={"masonry": ["stone", "cobblestone"]})

    assert load_tiers(registry, path=path).lights() == frozenset()


def test_the_off_tier_has_no_name_set(tiers: PaletteTiers) -> None:
    with pytest.raises(ValueError):
        tiers.names(Tier.OFF)


def test_a_valid_temp_file_loads(registry: Registry, tmp_path: Path) -> None:
    loaded = load_tiers(registry, path=tier_file(tmp_path))

    assert loaded.names(Tier.CORE) == {
        "minecraft:stone",
        "minecraft:cobblestone",
        "minecraft:lantern",
    }
    assert loaded.groups[Tier.DECOR]["furniture"] == ("minecraft:bell", "minecraft:barrel")


def test_a_name_the_drop_lacks_is_refused_with_a_suggestion(
    registry: Registry, tmp_path: Path
) -> None:
    path = tier_file(tmp_path, core={**VALID_CORE, "masonry": ["stone2", "cobblestone"]})

    message = refusal(registry, path)

    assert str(path) in message
    assert "core." in message
    assert "stone2" in message
    assert "did you mean" in message


def test_a_missing_tier_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, decor=None))

    assert "missing decor" in message


def test_an_unexpected_top_level_key_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, extra='drop = "26.2"'))

    assert "unexpected drop" in message


@pytest.mark.parametrize("schema", ["1", "3", "true"])
def test_another_schema_is_refused(registry: Registry, tmp_path: Path, schema: str) -> None:
    message = refusal(registry, tier_file(tmp_path, schema=schema))

    assert "schema" in message


def test_a_group_that_is_not_a_list_is_refused(registry: Registry, tmp_path: Path) -> None:
    path = tmp_path / "tiers.toml"
    path.write_text(
        'schema = 2\n[render]\nunrendered = []\n[core]\nmasonry = "stone"\n[decor]\n',
        encoding="utf-8",
    )

    message = refusal(registry, path)

    assert "core.masonry" in message
    assert "list" in message


def test_an_entry_that_is_not_a_string_is_refused(registry: Registry, tmp_path: Path) -> None:
    path = tmp_path / "tiers.toml"
    path.write_text(
        "schema = 2\n[render]\nunrendered = []\n[core]\nmasonry = [1]\n[decor]\n",
        encoding="utf-8",
    )

    message = refusal(registry, path)

    assert "core.masonry" in message
    assert "block name string" in message


def test_a_name_that_does_not_parse_is_refused(registry: Registry, tmp_path: Path) -> None:
    path = tier_file(tmp_path, core={**VALID_CORE, "masonry": ["oak stairs"]})

    message = refusal(registry, path)

    assert "oak stairs" in message
    assert "not states" in message


def test_an_undecodable_file_is_refused(registry: Registry, tmp_path: Path) -> None:
    path = tmp_path / "tiers.toml"
    path.write_bytes(b"\xff\xfe")

    message = refusal(registry, path)

    assert str(path) in message
    assert "cannot be read" in message


def test_a_state_with_properties_is_refused(registry: Registry, tmp_path: Path) -> None:
    path = tier_file(tmp_path, core={**VALID_CORE, "stairs": ["oak_stairs[facing=east]"]})

    message = refusal(registry, path)

    assert "oak_stairs[facing=east]" in message
    assert "not states" in message


def test_a_name_listed_twice_is_refused_naming_both_places(
    registry: Registry, tmp_path: Path
) -> None:
    path = tier_file(tmp_path, decor={**VALID_DECOR, "variants": ["minecraft:stone"]})

    message = refusal(registry, path)

    assert "minecraft:stone" in message
    assert "core.masonry" in message
    assert "decor.variants" in message


def test_a_split_wall_mounted_pair_is_refused(registry: Registry, tmp_path: Path) -> None:
    path = tier_file(
        tmp_path,
        core={**VALID_CORE, "light": ["lantern", "torch"]},
        decor={**VALID_DECOR, "light": ["wall_torch"]},
    )

    message = refusal(registry, path)

    assert "minecraft:wall_torch" in message
    assert "minecraft:torch" in message
    assert "decor" in message and "core" in message


def test_a_wall_mounted_block_without_its_standing_counterpart_is_refused(
    registry: Registry, tmp_path: Path
) -> None:
    path = tier_file(tmp_path, decor={**VALID_DECOR, "signs": ["oak_wall_sign"]})

    message = refusal(registry, path)

    assert "minecraft:oak_sign" in message
    assert "nowhere" in message


SHIPPED_UNRENDERED = frozenset(
    f"minecraft:{name}"
    for name in (
        "black_banner",
        "black_wall_banner",
        "blue_banner",
        "blue_wall_banner",
        "chest",
        "decorated_pot",
        "green_banner",
        "green_wall_banner",
        "red_banner",
        "red_wall_banner",
        "white_banner",
        "white_wall_banner",
        "yellow_banner",
        "yellow_wall_banner",
    )
)
"""The fourteen names drop 26.2 gives no drawable block model. The render lane is what proves it
(tests/test_coverage_sheet.py); this is the claim the shipped file makes."""


def test_the_shipped_annotation_names_the_fourteen_that_do_not_draw(tiers: PaletteTiers) -> None:
    assert tiers.unrendered == SHIPPED_UNRENDERED


def test_every_annotated_name_is_a_name_a_tier_lists(tiers: PaletteTiers) -> None:
    listed = tiers.names(Tier.CORE) | tiers.names(Tier.DECOR)

    assert tiers.unrendered <= listed


@pytest.mark.parametrize("name", sorted(SHIPPED_UNRENDERED))
def test_draws_is_false_for_an_annotated_name(tiers: PaletteTiers, name: str) -> None:
    assert not tiers.draws(name)
    assert not tiers.draws(name.removeprefix("minecraft:"))


@pytest.mark.parametrize("name", ["oak_planks", "minecraft:bell", "command_block"])
def test_draws_is_true_for_anything_not_annotated(tiers: PaletteTiers, name: str) -> None:
    assert tiers.draws(name)


def test_a_missing_render_table_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, render=None))

    assert "missing render" in message


def test_an_unexpected_key_inside_render_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, render="unrendered = []\nuntextured = []"))

    assert "[render]" in message
    assert "untextured" in message


def test_unrendered_that_is_not_a_list_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, render='unrendered = "chest"'))

    assert "render.unrendered" in message
    assert "list" in message


def test_an_annotated_name_the_drop_lacks_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, render='unrendered = ["stone2"]'))

    assert "render.unrendered" in message
    assert "stone2" in message


def test_an_annotated_name_in_no_tier_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, render='unrendered = ["chest"]'))

    assert "minecraft:chest" in message
    assert "in no tier" in message


def test_an_annotated_name_listed_twice_is_refused(registry: Registry, tmp_path: Path) -> None:
    message = refusal(registry, tier_file(tmp_path, render='unrendered = ["bell", "bell"]'))

    assert "minecraft:bell" in message
    assert "twice" in message
