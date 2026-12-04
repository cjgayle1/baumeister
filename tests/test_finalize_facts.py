import json
from pathlib import Path

import pytest

import baumeister
from baumeister.drop import DROP
from baumeister.finalize import (
    Kind,
    ShapeFacts,
    ShapeFactsInvalid,
    Side,
    default_facts,
    load_facts,
)
from baumeister.registry import Registry, default_registry

HORIZONTAL = frozenset(Side)


@pytest.fixture(scope="module")
def facts() -> ShapeFacts:
    return default_facts()


@pytest.fixture(scope="module")
def registry() -> Registry:
    return default_registry()


def test_the_facts_cover_exactly_the_registry(facts: ShapeFacts, registry: Registry) -> None:
    assert facts.names() == registry.names()
    assert facts.drop == DROP


def test_every_state_of_every_family_block_has_facts(facts: ShapeFacts, registry: Registry) -> None:
    for name in ("minecraft:oak_stairs", "minecraft:cobblestone_wall", "minecraft:oak_door"):
        facts.of(registry.default(name))


def test_stone_is_sturdy_everywhere_full_and_covers_a_wall(
    facts: ShapeFacts, registry: Registry
) -> None:
    stone = facts.of(registry.state("stone"))

    assert stone.sturdy == HORIZONTAL
    assert stone.full_block
    assert stone.covers_post
    assert stone.covers_side == HORIZONTAL


def test_a_bottom_slab_has_no_sturdy_side_and_covers_a_post(
    facts: ShapeFacts, registry: Registry
) -> None:
    slab = facts.of(registry.state("oak_slab[type=bottom]"))

    assert slab.sturdy == frozenset()
    assert not slab.full_block
    assert slab.covers_post


def test_a_top_stair_facing_west_is_sturdy_only_on_its_back(
    facts: ShapeFacts, registry: Registry
) -> None:
    stair = facts.of(registry.state("oak_stairs[facing=west,half=top,shape=straight]"))

    assert stair.sturdy == frozenset({Side.WEST})


def test_a_fence_is_neither_sturdy_nor_full(facts: ShapeFacts, registry: Registry) -> None:
    fence = facts.of(registry.state("oak_fence"))

    assert fence.sturdy == frozenset()
    assert not fence.full_block


@pytest.mark.parametrize(
    ("name", "kinds"),
    [
        ("oak_leaves", {Kind.CONNECTION_EXCEPTION}),
        ("shroomlight", set[Kind]()),
        ("carved_pumpkin", {Kind.CONNECTION_EXCEPTION}),
        ("red_shulker_box", {Kind.CONNECTION_EXCEPTION}),
        ("oak_fence", {Kind.FENCE, Kind.WOODEN_FENCE}),
        ("nether_brick_fence", {Kind.FENCE}),
        ("glass_pane", {Kind.BARS}),
        ("copper_bars", {Kind.BARS}),
        ("cobblestone_wall", {Kind.WALL}),
        ("torch", {Kind.WALL_POST_OVERRIDE}),
        ("oak_fence_gate", {Kind.FENCE_GATE}),
        ("oak_stairs", {Kind.STAIRS}),
        ("iron_door", {Kind.DOOR}),
    ],
)
def test_kinds_are_the_jar_tags_and_classes(facts: ShapeFacts, name: str, kinds: set[Kind]) -> None:
    assert facts.kinds(name) == kinds


def facts_path() -> Path:
    return Path(baumeister.__file__).parent / "data" / "finalize" / f"{DROP}.json"


def broken_facts(tmp_path: Path, **header: object) -> Path:
    payload = json.loads(facts_path().read_text(encoding="utf-8"))
    payload.update(header)
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "header",
    [{"schema": 2}, {"drop": "26.1"}, {"data_version": 9999}, {"bits": ["full_block"]}],
)
def test_a_table_for_another_drop_or_schema_is_refused_naming_the_generator(
    header: dict[str, object], tmp_path: Path
) -> None:
    with pytest.raises(ShapeFactsInvalid) as raised:
        load_facts(path=broken_facts(tmp_path, **header))

    assert "scripts/gen_registry.py" in str(raised.value)


def test_a_missing_table_is_refused_naming_the_generator(tmp_path: Path) -> None:
    with pytest.raises(ShapeFactsInvalid) as raised:
        load_facts(path=tmp_path / "nothing.json")

    assert "scripts/gen_registry.py" in str(raised.value)
