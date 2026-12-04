"""The default set: the pictures a first look consists of, for the two fixtures on disk.

The names are measured rather than derived here a second time, the way `test_views_levels.py`
asserts measured level signals: a test that recomputed the rule would agree with a broken rule.
The round trip against `parse_view` is the other half, because a name that does not read back as
itself is a file the renderer refuses to draw.
"""

from collections.abc import Callable

import pytest

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import EmptyBuild, default_views, parse_view

GridFactory = Callable[[str], Grid]

HUT_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
GATE_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "sec_z09_s")

STONE = BlockState("stone")


def two_floors_under_one_ceiling() -> Grid:
    """Two storeys whose ceilings are the same course, which is one cut name asked for twice.

    The left half stands on y 0 and the right half on y 2, and one slab at y 5 roofs both. Both
    floors are local maxima of the standing signal, so `detect_levels` reports two levels, and
    both take their cutaway at the same ceiling.
    """
    grid = Grid()
    grid.fill(0, 0, 0, 4, 0, 4, STONE)
    grid.fill(6, 2, 0, 10, 2, 4, STONE)
    grid.fill(0, 5, 0, 10, 5, 4, STONE)
    return grid


def test_the_hut_draws_four_iso_a_top_one_cutaway_and_one_section(
    fixture_grid: GridFactory,
) -> None:
    assert default_views(fixture_grid("hut")) == HUT_VIEWS


def test_a_build_with_no_detected_storey_draws_no_cutaway(fixture_grid: GridFactory) -> None:
    assert default_views(fixture_grid("gate_p1")) == GATE_VIEWS


def test_every_name_reads_back_as_itself(fixture_grid: GridFactory) -> None:
    for name in (*default_views(fixture_grid("hut")), *default_views(fixture_grid("gate_p1"))):
        assert parse_view(name).name == name


def test_two_levels_that_cut_at_one_height_ask_for_one_picture() -> None:
    names = default_views(two_floors_under_one_ceiling())

    assert names.count("cut_y05") == 1
    assert names == ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y05", "sec_x06_e")


def test_an_empty_build_has_no_default_set() -> None:
    with pytest.raises(EmptyBuild):
        default_views(Grid())
