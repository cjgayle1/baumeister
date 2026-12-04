"""What a MaterialSet guarantees: the coercion, the fallback chain, and one draw per pick.

The determinism invariant is the one that would be expensive to find later. A seed reproduces a
grid only if swapping a one-block palette for a weighted one leaves every later draw where it
was, so `pick` draws exactly once whatever the role holds (DP5). That is asserted here by
counting draws against a parallel generator at the same seed rather than by eyeballing output.

Prior art: `tests/test_block_state.py` for a value's parsing and equality,
`tests/test_palette.py` for the voice a refusal takes when a listed block is wrong.
"""

import inspect
import random

import pytest

from baumeister.api import materials as materials_module
from baumeister.api.errors import BadWeight
from baumeister.api.materials import MaterialSet, Role
from baumeister.block import BlockState

COBBLE = BlockState("cobblestone")
ANDESITE = BlockState("andesite")
TUFF = BlockState("tuff")
LOG = BlockState("stripped_spruce_log")

SEED = 1
DRAWS = 20


def advanced(count: int) -> float:
    generator = random.Random(SEED)
    for _ in range(count):
        generator.random()
    return generator.random()


def test_a_bare_block_string_is_a_set_of_one_role_and_one_block() -> None:
    materials = MaterialSet.of("cobblestone")

    assert materials.blocks() == (COBBLE,)
    assert materials.declared(Role.PRIMARY)
    assert not materials.declared(Role.SECONDARY)


def test_a_block_state_value_is_accepted_wherever_a_string_is() -> None:
    assert MaterialSet.of(COBBLE) == MaterialSet.of("cobblestone")
    assert MaterialSet.of("minecraft:cobblestone") == MaterialSet.of("cobblestone")


def test_a_plain_list_is_equal_weights_and_a_pair_list_keeps_what_was_written() -> None:
    plain = MaterialSet.of(["cobblestone", "andesite"])
    weighted = MaterialSet.of([("cobblestone", 3), ("andesite", 1)])

    assert plain.blocks() == (COBBLE, ANDESITE)
    assert weighted.blocks() == (COBBLE, ANDESITE)
    assert plain != weighted


def test_weights_are_kept_as_written_and_not_normalized() -> None:
    written = MaterialSet.of([("cobblestone", 3), ("andesite", 1)])
    quarters = MaterialSet.of([("cobblestone", 0.75), ("andesite", 0.25)])

    assert written != quarters
    assert written == MaterialSet.of([("cobblestone", 3), ("andesite", 1)])


def test_of_hands_an_existing_set_straight_back() -> None:
    materials = MaterialSet.of("cobblestone", trim="stripped_spruce_log")

    assert MaterialSet.of(materials) is materials


def test_of_over_an_existing_set_overrides_only_the_roles_it_is_given() -> None:
    base = MaterialSet.of("cobblestone", trim="stripped_spruce_log")

    widened = MaterialSet.of(base, accent="tuff")

    assert widened.blocks(Role.PRIMARY) == (COBBLE,)
    assert widened.blocks(Role.TRIM) == (LOG,)
    assert widened.blocks(Role.ACCENT) == (TUFF,)


@pytest.mark.parametrize("weight", [0, -1, -0.5])
def test_a_weight_at_or_below_zero_is_refused_naming_the_block(weight: float) -> None:
    with pytest.raises(BadWeight) as caught:
        MaterialSet.of([("cobblestone", 1), ("andesite", weight)])

    message = str(caught.value)
    assert "andesite" in message
    assert str(weight) in message


def test_a_role_with_no_blocks_at_all_is_refused_naming_the_role() -> None:
    with pytest.raises(BadWeight) as caught:
        MaterialSet.of("cobblestone", trim=[])

    assert "trim" in str(caught.value)


def test_a_set_without_a_primary_is_refused() -> None:
    with pytest.raises(BadWeight) as caught:
        MaterialSet(roles={Role.TRIM: ((COBBLE, 1.0),)})

    assert "primary" in str(caught.value)


def test_every_role_answers_through_the_fallback_chain() -> None:
    bare = MaterialSet.of("cobblestone")
    generator = random.Random(SEED)

    for role in Role:
        assert bare.pick(generator, role) == COBBLE
        assert bare.blocks(role) == (COBBLE,)


def test_the_fallback_stops_at_the_nearest_declared_role() -> None:
    materials = MaterialSet.of("cobblestone", secondary="andesite")
    generator = random.Random(SEED)

    assert materials.pick(generator, Role.ACCENT) == ANDESITE
    assert materials.pick(generator, Role.TRIM) == ANDESITE
    assert materials.pick(generator, Role.SECONDARY) == ANDESITE
    assert materials.pick(generator, Role.PRIMARY) == COBBLE


def test_declared_is_true_only_for_a_role_that_was_given() -> None:
    materials = MaterialSet.of("cobblestone", trim="stripped_spruce_log")

    assert materials.declared(Role.PRIMARY)
    assert materials.declared(Role.TRIM)
    assert not materials.declared(Role.SECONDARY)
    assert not materials.declared(Role.ACCENT)


def test_blocks_are_the_declared_order_with_no_weights_and_no_draw() -> None:
    materials = MaterialSet.of([("tuff", 0.5), ("cobblestone", 0.3), ("andesite", 0.2)])
    generator = random.Random(SEED)

    assert materials.blocks() == (TUFF, COBBLE, ANDESITE)
    assert generator.random() == advanced(0)


def test_one_block_and_four_blocks_consume_the_same_one_draw_per_pick() -> None:
    bare = MaterialSet.of("cobblestone")
    weighted = MaterialSet.of(
        [("cobblestone", 4), ("andesite", 3), ("tuff", 2), ("stripped_spruce_log", 1)]
    )

    for materials in (bare, weighted):
        generator = random.Random(SEED)
        for _ in range(DRAWS):
            materials.pick(generator)
        assert generator.random() == advanced(DRAWS)


def test_a_pick_through_the_fallback_chain_still_draws_exactly_once() -> None:
    materials = MaterialSet.of("cobblestone", secondary=["andesite", "tuff"])

    for role in Role:
        generator = random.Random(SEED)
        materials.pick(generator, role)

        assert generator.random() == advanced(1)


def test_the_same_seed_and_the_same_calls_give_the_same_blocks() -> None:
    materials = MaterialSet.of([("cobblestone", 3), ("andesite", 1)])

    first = [materials.pick(random.Random(SEED + step)) for step in range(10)]
    second = [materials.pick(random.Random(SEED + step)) for step in range(10)]

    assert first == second


def test_a_weighted_set_draws_near_the_ratios_it_was_written_with() -> None:
    materials = MaterialSet.of([("cobblestone", 3), ("andesite", 1)])
    generator = random.Random(SEED)

    picks = [materials.pick(generator) for _ in range(4000)]
    share = picks.count(COBBLE) / len(picks)

    assert 0.70 < share < 0.80


def test_a_material_set_is_a_frozen_value_that_hashes_by_its_roles() -> None:
    first = MaterialSet.of("cobblestone", trim="stripped_spruce_log")
    second = MaterialSet.of("cobblestone", trim="stripped_spruce_log")
    other = MaterialSet.of("cobblestone")

    assert first == second
    assert hash(first) == hash(second)
    assert len({first, second, other}) == 2


def test_the_module_never_reaches_for_the_registry() -> None:
    assert "baumeister.registry" not in inspect.getsource(materials_module)
