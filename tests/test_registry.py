import json
from pathlib import Path

import pytest

import baumeister
from baumeister.block import BlockState
from baumeister.drop import DATA_VERSION, DROP
from baumeister.registry import (
    BadPropertyValue,
    Registry,
    RegistryTableInvalid,
    ShapeFamily,
    UnknownBlock,
    UnknownProperty,
    default_registry,
    load_registry,
)

EXPECTED_BLOCKS = 1196

SPOT_CHECKS = {
    "minecraft:oak_stairs": (
        ("facing", "half", "shape", "waterlogged"),
        "minecraft:oak_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]",
        ShapeFamily.STAIRS,
    ),
    "minecraft:cobblestone_wall": (
        ("east", "north", "south", "up", "waterlogged", "west"),
        "minecraft:cobblestone_wall[east=none,north=none,south=none,up=true,"
        "waterlogged=false,west=none]",
        ShapeFamily.WALL,
    ),
    "minecraft:oak_door": (
        ("facing", "half", "hinge", "open", "powered"),
        "minecraft:oak_door[facing=north,half=lower,hinge=left,open=false,powered=false]",
        ShapeFamily.DOOR,
    ),
    "minecraft:glass_pane": (
        ("east", "north", "south", "waterlogged", "west"),
        "minecraft:glass_pane[east=false,north=false,south=false,waterlogged=false,west=false]",
        ShapeFamily.PANE,
    ),
}


@pytest.fixture(scope="module")
def registry() -> Registry:
    return default_registry()


def test_every_block_in_the_table_loads(registry: Registry) -> None:
    assert len(registry.names()) == EXPECTED_BLOCKS
    assert registry.drop == DROP
    assert registry.data_version == DATA_VERSION
    assert all(entry.default.name == name for name, entry in registry.entries.items())


@pytest.mark.parametrize("name", list(SPOT_CHECKS))
def test_a_spot_checked_block_carries_what_the_game_carries(name: str, registry: Registry) -> None:
    properties, default, family = SPOT_CHECKS[name]

    entry = registry.entry(name)

    assert tuple(sorted(entry.properties)) == properties
    assert str(entry.default) == default
    assert entry.family is family


def test_a_bare_name_finds_the_same_block(registry: Registry) -> None:
    assert registry.entry("oak_stairs") is registry.entry("minecraft:oak_stairs")
    assert registry.has("stone")
    assert not registry.has("stone2")


def test_state_fills_a_partial_state_from_the_default(registry: Registry) -> None:
    assert str(registry.state("oak_stairs[facing=east]")) == (
        "minecraft:oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]"
    )


def test_state_on_a_bare_name_is_the_default(registry: Registry) -> None:
    assert registry.state("oak_door") == registry.default("oak_door")
    assert registry.state("stone") == BlockState("minecraft:stone")


def test_state_keeps_what_the_caller_set(registry: Registry) -> None:
    state = registry.state("oak_door[facing=south,hinge=right]")

    assert state.get("facing") == "south"
    assert state.get("hinge") == "right"
    assert state.get("half") == "lower"


def test_validate_accepts_a_complete_state_built_by_hand(registry: Registry) -> None:
    registry.validate(
        BlockState(
            "oak_stairs",
            (
                ("facing", "east"),
                ("half", "bottom"),
                ("shape", "straight"),
                ("waterlogged", "false"),
            ),
        )
    )


def test_family_is_reachable_by_name(registry: Registry) -> None:
    assert registry.family("cobblestone_wall") is ShapeFamily.WALL
    assert registry.family("copper_bars") is ShapeFamily.PANE
    assert registry.family("oak_fence") is ShapeFamily.FENCE
    assert registry.family("rail") is ShapeFamily.OTHER


def test_the_default_registry_is_loaded_once(registry: Registry) -> None:
    assert default_registry() is default_registry()
    assert default_registry() is registry


def test_errors_name_the_unknown_block(registry: Registry) -> None:
    with pytest.raises(UnknownBlock) as raised:
        registry.state("oak_stairs2")

    message = str(raised.value)
    assert "minecraft:oak_stairs2" in message
    assert "minecraft:oak_stairs" in message


def test_errors_name_the_unknown_property_and_what_the_block_carries(registry: Registry) -> None:
    with pytest.raises(UnknownProperty) as raised:
        registry.state("oak_stairs[nope=1]")

    message = str(raised.value)
    assert "minecraft:oak_stairs" in message
    assert "nope" in message
    assert "facing, half, shape, waterlogged" in message


def test_errors_name_the_bad_value_and_the_allowed_values(registry: Registry) -> None:
    with pytest.raises(BadPropertyValue) as raised:
        registry.state("oak_stairs[facing=up]")

    message = str(raised.value)
    assert "minecraft:oak_stairs" in message
    assert "facing=up" in message
    assert "north, south, west, east" in message


def table_path() -> Path:
    return Path(baumeister.__file__).parent / "data" / "registry" / f"{DROP}.json"


def broken_table(tmp_path: Path, **header: object) -> Path:
    payload = json.loads(table_path().read_text(encoding="utf-8"))
    payload.update(header)
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "header",
    [
        {"schema": 2},
        {"drop": "26.1"},
        {"data_version": 9999},
    ],
)
def test_a_table_for_another_pin_is_refused_by_name(
    header: dict[str, object], tmp_path: Path
) -> None:
    with pytest.raises(RegistryTableInvalid) as raised:
        load_registry(path=broken_table(tmp_path, **header))

    assert "scripts/gen_registry.py" in str(raised.value)


def test_a_missing_table_is_refused_by_name(tmp_path: Path) -> None:
    with pytest.raises(RegistryTableInvalid) as raised:
        load_registry(path=tmp_path / "nothing.json")

    assert "scripts/gen_registry.py" in str(raised.value)
