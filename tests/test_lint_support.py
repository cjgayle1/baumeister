"""The tie that keeps lint's copy of the standable rule from drifting from the API's.

`lint/support.py` states DP18's rule again rather than importing it, because step 5 claims
`src/baumeister/api/` and a lint that reached into its privates would break on the day that step
lands (DP33). Two spellings of one rule need a test that says they are one rule, so this file
imports the private `_holds_from_below` deliberately and asserts the two agree for every block the
shape-facts table carries. If this test ever fails, one of the two moved and the other did not.
"""

import pytest

from baumeister.api.interior import _holds_from_below  # pyright: ignore[reportPrivateUsage]
from baumeister.block import BlockState
from baumeister.finalize.facts import default_facts
from baumeister.lint import stands_on
from baumeister.registry import default_registry

NAMES = sorted(default_facts().names() & default_registry().names())


@pytest.mark.parametrize("name", NAMES)
def test_lint_and_the_api_agree_on_what_offers_a_top_face(name: str) -> None:
    registry = default_registry()
    state = registry.complete(registry.default(name))

    assert stands_on(state, registry, default_facts()) == _holds_from_below(state)


def test_the_table_is_not_empty() -> None:
    """A parametrized test over nothing passes, which is the way this tie could rot silently."""
    assert len(NAMES) > 100


def test_air_and_a_block_no_drop_ever_had_are_not_something_to_stand_on() -> None:
    registry = default_registry()

    assert not stands_on(BlockState("air"), registry, default_facts())
    assert not stands_on(BlockState("not_a_block_in_any_drop"), registry, default_facts())


def test_a_state_the_facts_table_cannot_key_on_is_not_something_to_stand_on() -> None:
    """Lint reads finished builds, where a malformed state is a thing to report and never a
    reason to refuse."""
    registry = default_registry()
    broken = BlockState.parse("oak_stairs[facing=up]")

    assert not stands_on(broken, registry, default_facts())
