"""What the decorator records, what it refuses, and what it leaves on a cell.

Every function registered here is a throwaway defined in this file, so the shipped catalog stays
empty at the end of step 1 and step 2 has a number to change. The catalog is module state, so the
fixture snapshots it and puts it back, the way a test that touches a cached loader does.

The label cases are the whole point of the attribution seam: a write inside a registered function
carries its name, a write outside one carries nothing, a nested call leaves the innermost name
(DP7), and a function that raises leaves the stack as it found it.
"""

import random
from collections.abc import Iterator
from typing import NamedTuple

import pytest

from baumeister.api import registration
from baumeister.api.errors import BadContext, NotRegisterable, UnknownRegistration
from baumeister.api.registration import Kind, catalog, entry, primitive, technique
from baumeister.blueprint import BuildContext
from baumeister.grid import Grid
from baumeister.registry import default_registry


@pytest.fixture(autouse=True)
def fresh_catalog() -> Iterator[None]:
    before = dict(registration._CATALOG)  # pyright: ignore[reportPrivateUsage]
    registration._CATALOG.clear()  # pyright: ignore[reportPrivateUsage]
    yield
    registration._CATALOG.clear()  # pyright: ignore[reportPrivateUsage]
    registration._CATALOG.update(before)  # pyright: ignore[reportPrivateUsage]


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


@pytest.fixture
def built() -> Built:
    grid = Grid()
    return Built(grid, BuildContext(grid, random.Random(0), default_registry()))


def labels(built: Built) -> list[str | None]:
    return [event.label for event in built.grid.events]


def test_a_registered_function_keeps_its_signature_docstring_and_module() -> None:
    @primitive
    def plinth(b: BuildContext, height: int = 1) -> int:
        """A course of stone under a wall."""
        return height

    found = entry("plinth")

    assert found.kind is Kind.PRIMITIVE
    assert found.doc == "A course of stone under a wall."
    assert found.module == __name__
    assert list(found.signature.parameters) == ["b", "height"]
    assert found.signature.parameters["height"].default == 1
    assert "*args" not in str(found.signature)


def test_the_wrapper_is_transparent_about_its_own_signature_and_return() -> None:
    @technique
    def corner_pillars(b: BuildContext, material: str) -> str:
        """Pillars at the four corners."""
        return material

    assert corner_pillars.__name__ == "corner_pillars"
    assert corner_pillars.__doc__ == "Pillars at the four corners."
    assert corner_pillars(_bare_context(), "cobblestone") == "cobblestone"


def test_an_exception_from_the_function_comes_through_unchanged() -> None:
    @primitive
    def steep(b: BuildContext) -> None:
        """Raises, so the wrapper can be caught not swallowing it."""
        raise ValueError("the roof is too steep")

    with pytest.raises(ValueError, match="the roof is too steep"):
        steep(_bare_context())


def test_a_function_whose_first_parameter_is_not_b_is_refused_at_import() -> None:
    with pytest.raises(NotRegisterable) as caught:

        @primitive
        def walls(region: object, material: str) -> None:
            """Takes a region first, which is not the shape."""

    message = str(caught.value)
    assert "walls" in message
    assert "region" in message


def test_a_function_with_no_parameters_at_all_is_refused() -> None:
    with pytest.raises(NotRegisterable) as caught:

        @primitive
        def nothing() -> None:
            """Takes nothing."""

    assert "nothing" in str(caught.value)


@pytest.mark.parametrize("body", ["", "   "])
def test_a_function_with_no_docstring_is_refused_at_import(body: str) -> None:
    def blank(b: BuildContext) -> None:
        pass

    blank.__doc__ = body or None

    with pytest.raises(NotRegisterable) as caught:
        primitive(blank)

    assert "docstring" in str(caught.value)


def test_a_name_already_in_the_catalog_is_refused() -> None:
    @primitive
    def floor(b: BuildContext) -> None:
        """The first one."""

    with pytest.raises(NotRegisterable) as caught:

        @technique
        def floor(b: BuildContext) -> None:
            """The second one, with the same name."""

    assert "already registered" in str(caught.value)


def test_a_call_whose_first_argument_is_not_a_context_is_refused() -> None:
    @primitive
    def beam(b: BuildContext, length: int) -> None:
        """A beam."""

    with pytest.raises(BadContext) as caught:
        beam(7, 3)  # type: ignore[arg-type]

    assert "beam" in str(caught.value)

    with pytest.raises(BadContext):
        beam()  # type: ignore[call-arg]


def test_a_write_inside_a_registered_function_carries_its_name(built: Built) -> None:
    @primitive
    def plate(b: BuildContext) -> None:
        """A two by one plate."""
        b.fill(0, 0, 0, 1, 0, 0, "stone")

    plate(built.b)

    assert labels(built) == ["plate", "plate"]


def test_a_write_outside_a_registered_function_carries_nothing(built: Built) -> None:
    built.b.set_block(0, 0, 0, "stone")

    assert labels(built) == [None]


def test_a_nested_call_leaves_the_innermost_name_on_the_cell(built: Built) -> None:
    @primitive
    def course(b: BuildContext) -> None:
        """One block, written by the primitive."""
        b.set_block(1, 0, 0, "stone")

    @technique
    def banded(b: BuildContext) -> None:
        """Writes one cell itself and hands the next to a primitive."""
        b.set_block(0, 0, 0, "cobblestone")
        course(b)
        b.set_block(2, 0, 0, "cobblestone")

    banded(built.b)

    assert labels(built) == ["banded", "course", "banded"]


def test_a_function_that_raises_leaves_the_stack_as_it_found_it(built: Built) -> None:
    @primitive
    def broken(b: BuildContext) -> None:
        """Writes one cell and then falls over."""
        b.set_block(0, 0, 0, "stone")
        raise ValueError("no")

    with pytest.raises(ValueError, match="no"):
        broken(built.b)
    built.b.set_block(1, 0, 0, "stone")

    assert labels(built) == ["broken", None]
    assert built.b.label is None


def test_the_label_is_none_by_default_and_popped_on_the_way_out(built: Built) -> None:
    assert built.b.label is None

    with built.b.labelled("outer"):
        assert built.b.label == "outer"
        with built.b.labelled("inner"):
            assert built.b.label == "inner"
        assert built.b.label == "outer"

    assert built.b.label is None


def test_the_catalog_is_sorted_by_kind_then_name() -> None:
    @technique
    def zigzag(b: BuildContext) -> None:
        """A technique whose name sorts last."""

    @primitive
    def walls(b: BuildContext) -> None:
        """A primitive whose name sorts last among primitives."""

    @primitive
    def arch(b: BuildContext) -> None:
        """A primitive whose name sorts first."""

    assert [found.name for found in catalog()] == ["arch", "walls", "zigzag"]
    assert [found.name for found in catalog(Kind.PRIMITIVE)] == ["arch", "walls"]
    assert [found.name for found in catalog(Kind.TECHNIQUE)] == ["zigzag"]


def test_an_unknown_name_suggests_the_close_ones() -> None:
    @primitive
    def gable_roof(b: BuildContext) -> None:
        """A gable roof."""

    with pytest.raises(UnknownRegistration) as caught:
        entry("gable_rof")

    assert "gable_roof" in str(caught.value)


def test_an_unknown_name_with_nothing_close_says_how_big_the_catalog_is() -> None:
    with pytest.raises(UnknownRegistration) as caught:
        entry("nothing_like_this")

    assert "0 registered functions" in str(caught.value)


def _bare_context() -> BuildContext:
    return BuildContext(Grid(), random.Random(0), default_registry())
