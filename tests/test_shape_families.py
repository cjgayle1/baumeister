import json
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import cast

import pytest

import baumeister
from baumeister.drop import DROP
from baumeister.registry import (
    FINALIZER_OWNED,
    ShapeFamily,
    default_registry,
    family_of,
    owned_properties,
)

BOOLEAN = ["true", "false"]
WALL_SIDE = ["none", "low", "tall"]

FAMILY_COUNTS = {
    "full": 432,
    "other": 519,
    "slab": 68,
    "stairs": 64,
    "wall": 32,
    "pane": 26,
    "door": 21,
    "trapdoor": 21,
    "fence": 13,
}

SIGNATURES: dict[str, tuple[str, Mapping[str, Sequence[str]], ShapeFamily]] = {
    "stone": ("minecraft:stone", {}, ShapeFamily.FULL),
    "waterloggable nothing else": (
        "minecraft:conduit",
        {"waterlogged": BOOLEAN},
        ShapeFamily.FULL,
    ),
    "oak_stairs": (
        "minecraft:oak_stairs",
        {
            "facing": ["north", "south", "west", "east"],
            "half": ["top", "bottom"],
            "shape": ["straight", "inner_left", "inner_right", "outer_left", "outer_right"],
            "waterlogged": BOOLEAN,
        },
        ShapeFamily.STAIRS,
    ),
    "oak_slab": (
        "minecraft:oak_slab",
        {"type": ["top", "bottom", "double"], "waterlogged": BOOLEAN},
        ShapeFamily.SLAB,
    ),
    "oak_door": (
        "minecraft:oak_door",
        {
            "facing": ["north", "south", "west", "east"],
            "half": ["upper", "lower"],
            "hinge": ["left", "right"],
            "open": BOOLEAN,
            "powered": BOOLEAN,
        },
        ShapeFamily.DOOR,
    ),
    "oak_trapdoor": (
        "minecraft:oak_trapdoor",
        {
            "facing": ["north", "south", "west", "east"],
            "half": ["top", "bottom"],
            "open": BOOLEAN,
            "powered": BOOLEAN,
            "waterlogged": BOOLEAN,
        },
        ShapeFamily.TRAPDOOR,
    ),
    "cobblestone_wall": (
        "minecraft:cobblestone_wall",
        {
            "east": WALL_SIDE,
            "north": WALL_SIDE,
            "south": WALL_SIDE,
            "up": BOOLEAN,
            "waterlogged": BOOLEAN,
            "west": WALL_SIDE,
        },
        ShapeFamily.WALL,
    ),
    "oak_fence": (
        "minecraft:oak_fence",
        {
            "east": BOOLEAN,
            "north": BOOLEAN,
            "south": BOOLEAN,
            "waterlogged": BOOLEAN,
            "west": BOOLEAN,
        },
        ShapeFamily.FENCE,
    ),
    "glass_pane": (
        "minecraft:glass_pane",
        {
            "east": BOOLEAN,
            "north": BOOLEAN,
            "south": BOOLEAN,
            "waterlogged": BOOLEAN,
            "west": BOOLEAN,
        },
        ShapeFamily.PANE,
    ),
    "iron_bars": (
        "minecraft:iron_bars",
        {
            "east": BOOLEAN,
            "north": BOOLEAN,
            "south": BOOLEAN,
            "waterlogged": BOOLEAN,
            "west": BOOLEAN,
        },
        ShapeFamily.PANE,
    ),
    "copper_bars": (
        "minecraft:copper_bars",
        {
            "east": BOOLEAN,
            "north": BOOLEAN,
            "south": BOOLEAN,
            "waterlogged": BOOLEAN,
            "west": BOOLEAN,
        },
        ShapeFamily.PANE,
    ),
    "rail is not stairs": (
        "minecraft:rail",
        {
            "shape": [
                "north_south",
                "east_west",
                "ascending_east",
                "ascending_west",
                "ascending_north",
                "ascending_south",
                "south_east",
                "south_west",
                "north_west",
                "north_east",
            ],
            "waterlogged": BOOLEAN,
        },
        ShapeFamily.OTHER,
    ),
    "chest is not a slab": (
        "minecraft:chest",
        {
            "facing": ["north", "south", "west", "east"],
            "type": ["single", "left", "right"],
            "waterlogged": BOOLEAN,
        },
        ShapeFamily.OTHER,
    ),
    "vine is not a fence": (
        "minecraft:vine",
        {
            "east": BOOLEAN,
            "north": BOOLEAN,
            "south": BOOLEAN,
            "up": BOOLEAN,
            "west": BOOLEAN,
        },
        ShapeFamily.OTHER,
    ),
    "tripwire is not a fence": (
        "minecraft:tripwire",
        {
            "attached": BOOLEAN,
            "disarmed": BOOLEAN,
            "east": BOOLEAN,
            "north": BOOLEAN,
            "powered": BOOLEAN,
            "south": BOOLEAN,
            "west": BOOLEAN,
        },
        ShapeFamily.OTHER,
    ),
    "pale_moss_carpet is not a wall": (
        "minecraft:pale_moss_carpet",
        {
            "bottom": BOOLEAN,
            "east": WALL_SIDE,
            "north": WALL_SIDE,
            "south": WALL_SIDE,
            "west": WALL_SIDE,
        },
        ShapeFamily.OTHER,
    ),
}


def table_path() -> Path:
    return Path(baumeister.__file__).parent / "data" / "registry" / f"{DROP}.json"


def committed_blocks() -> dict[str, dict[str, object]]:
    payload = json.loads(table_path().read_text(encoding="utf-8"))
    return cast(dict[str, dict[str, object]], payload["blocks"])


@pytest.mark.parametrize("case", list(SIGNATURES))
def test_a_signature_lands_in_its_family(case: str) -> None:
    name, properties, expected = SIGNATURES[case]

    assert family_of(name, properties) == expected


def test_a_bare_name_splits_panes_from_fences_the_same_way() -> None:
    sides = {side: BOOLEAN for side in ("north", "south", "east", "west")}

    assert family_of("glass_pane", sides) is ShapeFamily.PANE
    assert family_of("oak_fence", sides) is ShapeFamily.FENCE


def test_every_committed_family_is_what_the_signature_says() -> None:
    derived = {
        name: str(family_of(name, cast(dict[str, list[str]], entry["properties"])))
        for name, entry in committed_blocks().items()
    }
    committed = {name: entry["family"] for name, entry in committed_blocks().items()}

    assert derived == committed


def test_the_table_holds_the_pinned_family_counts() -> None:
    blocks = committed_blocks()

    assert sum(FAMILY_COUNTS.values()) == len(blocks)
    assert dict(Counter(cast(str, entry["family"]) for entry in blocks.values())) == FAMILY_COUNTS


def test_the_owned_table_holds_exactly_the_five_d7_families() -> None:
    assert set(FINALIZER_OWNED) == {
        ShapeFamily.FENCE,
        ShapeFamily.PANE,
        ShapeFamily.WALL,
        ShapeFamily.STAIRS,
        ShapeFamily.DOOR,
    }


@pytest.mark.parametrize("family", [ShapeFamily.FENCE, ShapeFamily.PANE])
def test_fences_and_panes_own_the_four_sides_and_nothing_else(family: ShapeFamily) -> None:
    assert owned_properties(family) == frozenset({"north", "south", "east", "west"})


def test_a_wall_owns_the_four_sides_and_its_post() -> None:
    assert owned_properties(ShapeFamily.WALL) == frozenset({"north", "south", "east", "west", "up"})


def test_stairs_own_their_shape_and_not_where_they_face() -> None:
    owned = owned_properties(ShapeFamily.STAIRS)

    assert owned == frozenset({"shape"})
    assert not owned & {"facing", "half"}


def test_a_door_owns_its_hinge_and_nothing_the_blueprint_chose() -> None:
    owned = owned_properties(ShapeFamily.DOOR)

    assert owned == frozenset({"hinge"})
    assert not owned & {"facing", "half", "open", "powered"}


@pytest.mark.parametrize(
    "family", [ShapeFamily.FULL, ShapeFamily.SLAB, ShapeFamily.TRAPDOOR, ShapeFamily.OTHER]
)
def test_a_family_the_finalizer_leaves_alone_owns_nothing(family: ShapeFamily) -> None:
    assert owned_properties(family) == frozenset()


@pytest.mark.parametrize(
    "name",
    ["oak_fence", "glass_pane", "iron_bars", "cobblestone_wall", "oak_stairs", "oak_door"],
)
def test_every_owned_property_is_one_the_block_really_has(name: str) -> None:
    entry = default_registry().entry(name)
    owned = owned_properties(entry.family)

    assert owned
    assert owned <= set(entry.properties)
