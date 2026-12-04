import pytest

from baumeister.block import BlockState, MalformedState


def test_a_bare_name_is_namespaced() -> None:
    assert BlockState("oak_fence") == BlockState.parse("minecraft:oak_fence")
    assert str(BlockState("stone")) == "minecraft:stone"


def test_a_namespaced_name_is_left_alone() -> None:
    assert BlockState.parse("baumeister:nothing").name == "baumeister:nothing"


@pytest.mark.parametrize(
    "text",
    [
        "minecraft:stone",
        "minecraft:oak_stairs[facing=east]",
        "minecraft:oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]",
    ],
)
def test_the_formatter_is_the_inverse_of_the_parser(text: str) -> None:
    state = BlockState.parse(text)

    assert str(state) == text
    assert BlockState.parse(str(state)) == state


def test_properties_format_sorted_whatever_order_they_arrive_in() -> None:
    state = BlockState.parse("oak_stairs[half=bottom,facing=east]")

    assert str(state) == "minecraft:oak_stairs[facing=east,half=bottom]"


def test_property_order_does_not_change_the_value() -> None:
    scrambled = BlockState("oak_stairs", (("half", "bottom"), ("facing", "east")))
    ordered = BlockState("minecraft:oak_stairs", (("facing", "east"), ("half", "bottom")))

    assert scrambled == ordered
    assert hash(scrambled) == hash(ordered)


def test_a_state_works_as_a_dict_key() -> None:
    palette = {BlockState.parse("oak_stairs[facing=east]"): 0, BlockState("stone"): 1}

    assert palette[BlockState.parse("minecraft:oak_stairs[facing=east]")] == 0
    assert palette[BlockState.parse("stone")] == 1


def test_get_reads_one_property() -> None:
    state = BlockState.parse("oak_stairs[facing=east,half=top]")

    assert state.get("facing") == "east"
    assert state.get("waterlogged") is None


def test_as_dict_is_a_mapping_view() -> None:
    assert BlockState.parse("oak_stairs[facing=east,half=top]").as_dict() == {
        "facing": "east",
        "half": "top",
    }


def test_with_properties_returns_a_new_value_and_leaves_the_original_alone() -> None:
    original = BlockState.parse("oak_stairs[facing=east,half=bottom]")

    changed = original.with_properties(half="top", waterlogged="true")

    assert str(changed) == "minecraft:oak_stairs[facing=east,half=top,waterlogged=true]"
    assert str(original) == "minecraft:oak_stairs[facing=east,half=bottom]"


def test_the_value_is_frozen() -> None:
    state = BlockState("stone")

    with pytest.raises(Exception):  # noqa: B017
        state.name = "minecraft:dirt"  # type: ignore[misc]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "[facing=east]",
        "oak_stairs[facing=east",
        "oak_stairs[]",
        "oak_stairs[facing]",
        "oak_stairs[facing=east,facing=west]",
        "oak_stairs[facing = east]",
        "oak_stairs[facing=east, half=bottom]",
        "minecraft:mod:oak_stairs",
        ":oak_stairs",
        "oak_stairs:",
        "oak_stairs]",
        "oak stairs",
    ],
)
def test_a_malformed_state_is_rejected_and_the_message_names_the_input(text: str) -> None:
    with pytest.raises(MalformedState) as raised:
        BlockState.parse(text)

    assert repr(text) in str(raised.value) or repr(text.strip()) in str(raised.value)
