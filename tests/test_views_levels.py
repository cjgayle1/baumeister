"""Which of the two answers a build gets, and where the ceiling clause lives or dies.

`detect_levels` asks the rooms first and falls back to the headroom heuristic (D17), so every
test here says which one it means. The heuristic's own tests call `levels_by_headroom`, because
it is the function that still has a signal and a threshold and it is the one whose corrected
clause has to keep being proved.

Neither fixture exercises that clause on its own: the hut has one storey and `gate_p1` has no
interior at all, so a detector that counted every cell with headroom would still find one level
in the hut and none in the gate. The hand-built two-storey house and the roofless courtyard are
what fail that detector, because its signal peaks on the roof. The courtyard is also the shape
that keeps the fallback in the codebase: it has no enclosed air, so no room derives from it and
the heuristic is the only thing that can answer.
"""

from collections.abc import Callable

import pytest

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import (
    Axis,
    EmptyBuild,
    Level,
    Section,
    Side,
    default_section,
    detect_levels,
    levels_by_headroom,
)

GridFactory = Callable[[str], Grid]

STONE = BlockState("stone")
PLANKS = BlockState("oak_planks")
TORCH = BlockState("torch")
CARPET = BlockState("white_carpet")

SIDE = 8
STOREY = 4
HUT_INTERIOR = 25
"""The hut's 5x5 floor. The heuristic counts 32, because it also counts the porch deck."""

FURNISHED_INTERIOR = 23


def storeys(count: int, *, roofed: bool = True) -> Grid:
    """A 9x9 house: a slab every STOREY courses, perimeter walls between them, a roof on top."""
    grid = Grid()
    for storey in range(count):
        floor = storey * STOREY
        grid.fill(0, floor, 0, SIDE, floor, SIDE, PLANKS)
        for y in range(floor + 1, floor + STOREY):
            grid.fill(0, y, 0, SIDE, y, 0, STONE)
            grid.fill(0, y, SIDE, SIDE, y, SIDE, STONE)
            grid.fill(0, y, 0, 0, y, SIDE, STONE)
            grid.fill(SIDE, y, 0, SIDE, y, SIDE, STONE)
    if roofed:
        grid.fill(0, count * STOREY, 0, SIDE, count * STOREY, SIDE, PLANKS)
    return grid


def wide() -> Grid:
    grid = Grid()
    grid.fill(0, 0, 0, 9, 0, 3, STONE)
    return grid


def square() -> Grid:
    grid = Grid()
    grid.fill(0, 0, 0, 5, 0, 5, STONE)
    return grid


def test_the_hut_is_one_storey_read_at_the_course_above_its_floor(
    fixture_grid: GridFactory,
) -> None:
    report = levels_by_headroom(fixture_grid("hut"))

    assert report.signal == (32, 0, 0, 0, 0)
    assert report.threshold == 4
    assert report.levels == (Level(floor_y=0, plan_y=1, cut_y=4, standing=32),)
    assert not report.derived


def test_the_hut_has_a_room_so_the_heuristic_never_runs(fixture_grid: GridFactory) -> None:
    """The same storey at the same courses, standing on the interior rather than on the porch."""
    report = detect_levels(fixture_grid("hut"))

    assert report.derived
    assert report.signal == ()
    assert report.threshold == 0
    assert report.levels == (Level(floor_y=0, plan_y=1, cut_y=4, standing=HUT_INTERIOR),)


def test_a_flat_layout_has_no_storeys_to_cut_away(fixture_grid: GridFactory) -> None:
    """No enclosed air, so the fallback answers and reports the evidence it answered on."""
    report = detect_levels(fixture_grid("gate_p1"))

    assert not report.derived
    assert report.signal == (0, 0)
    assert report.threshold == 4
    assert report.levels == ()


def test_a_two_storey_house_is_two_levels_cut_at_its_two_ceilings() -> None:
    report = levels_by_headroom(storeys(2))

    assert report.signal == (49, 0, 0, 0, 49, 0, 0, 0, 0)
    assert report.threshold == 5
    assert [level.floor_y for level in report.levels] == [0, 4]
    assert [level.cut_y for level in report.levels] == [4, 8]
    assert [level.plan_y for level in report.levels] == [1, 5]


def test_the_rooms_and_the_heuristic_agree_where_both_can_answer() -> None:
    """A walled two-storey house is the one shape both read correctly, so it is the strongest
    available evidence that swapping the source changed no storey that was already right."""
    derived = detect_levels(storeys(2))

    assert derived.derived
    assert derived.levels == levels_by_headroom(storeys(2)).levels


def test_a_roofless_courtyard_is_not_a_storey() -> None:
    """No room derives from it either, so this is the fallback answering and saying so."""
    report = detect_levels(storeys(1, roofed=False))

    assert not report.derived
    assert report.signal == (0, 0, 0, 0)
    assert report.levels == ()


def test_furniture_on_a_floor_does_not_invent_a_storey(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")
    hut.set_block(2, 1, 2, TORCH)
    hut.set_block(3, 1, 3, CARPET)

    report = levels_by_headroom(hut)

    assert report.signal == (30, 2, 0, 0, 0)
    assert len(report.levels) == 1
    assert report.levels[0].floor_y == 0


def test_furniture_on_a_floor_is_not_a_room_either(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")
    hut.set_block(2, 1, 2, TORCH)
    hut.set_block(3, 1, 3, CARPET)

    report = detect_levels(hut)

    assert len(report.levels) == 1
    assert report.levels[0].standing == FURNISHED_INTERIOR


def test_the_default_section_cuts_the_longer_axis_in_the_middle(
    fixture_grid: GridFactory,
) -> None:
    assert default_section(fixture_grid("hut")) == Section(Axis.Z, 5, Side.SOUTH)
    assert default_section(fixture_grid("gate_p1")) == Section(Axis.Z, 9, Side.SOUTH)


def test_a_build_wider_than_it_is_long_is_sectioned_across_x() -> None:
    assert default_section(wide()) == Section(Axis.X, 5, Side.EAST)


def test_a_square_footprint_breaks_its_tie_toward_x() -> None:
    assert default_section(square()) == Section(Axis.X, 3, Side.EAST)


def test_neither_question_has_an_answer_over_an_empty_build() -> None:
    """An empty build has no rooms either, so the refusal still comes from the fallback."""
    with pytest.raises(EmptyBuild):
        detect_levels(Grid())
    with pytest.raises(EmptyBuild):
        levels_by_headroom(Grid())
    with pytest.raises(EmptyBuild):
        default_section(Grid())
