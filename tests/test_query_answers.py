"""The three answers: exact goldens, and the properties a golden cannot state (D13).

The done-condition of the step sits here. `plan_answer` on a grid read back out of a run has to
reproduce `tests/goldens/hut_plan_y01.txt` byte for byte, which proves two things at once: the
drawing has not changed, and reading a build back out of `final.schem` loses nothing.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from baumeister.block import BlockState
from baumeister.grid import Cell, Grid
from baumeister.query import (
    Answer,
    QueryError,
    UnknownLevel,
    block_answer,
    plan_answer,
    read_run,
    stats_answer,
)
from baumeister.rooms import derive_rooms
from baumeister.views import (
    COUNT_COLUMN,
    FLOOR_CHARACTER,
    LEGEND,
    TOP_MATERIALS,
    EmptyBuild,
    ViewError,
)

GridFactory = Callable[[str], Grid]
GoldenCheck = Callable[[str, str], None]
RunFactory = Callable[[str], Path]

GOLDENS = Path(__file__).resolve().parent / "goldens"

HUT_DOOR = (4, 1, 2)
HUT_AIR = (3, 1, 4)
HUT_OUTSIDE = (3, 1, 10)
HUT_CUT_Y = 4
CROWDED = 12
ORIENTED = "oriented"
HUT_STAIR_FACINGS = 4
LEVEL_ROW = "  level "
ROOM_ROW = "    room "
SIGNAL_ROW = "  signal "
CLEAN = "gate_p2"
DEFECT_TWIN = "gate_p2_defects"
GATE_LEVELS = 2
GATE_ROOMS = 5
NO_DOORS = "0 doors"
NO_LIGHTS = "0 lights"

STOREY_SIDE = 7
GROUND_Y, UPPER_Y, ROOF_Y = 0, 4, 8
WALL_COURSES = (1, 2, 5, 6)
UPPER_HOLE = (3, 3)
STOREY_OPENINGS = (0, 1)
"""What the two storeys of `two_storey` have open: a whole ground floor and one missing plank."""


def hut(run_directory: RunFactory) -> Grid:
    """The hut as a query sees it: read back out of a run's `final.schem`."""
    return read_run(run_directory("hut")).grid


def stats(grid: Grid) -> Answer:
    """The table with the origin a finalized grid still in the blueprint's frame has: its own
    minimum corner. The goldens pass the one read out of the run instead."""
    bounds = grid.bounds()
    return stats_answer(grid, origin=bounds.min if bounds is not None else Cell(0, 0, 0))


def crowded(count: int) -> Grid:
    """One cell of each of `count` materials, each with a different count, so the order is total."""
    grid = Grid()
    for index in range(count):
        for repeat in range(index + 1):
            grid.set_block(repeat, 0, index, BlockState(f"stone_{index:02d}"))
    return grid


def two_storey() -> Grid:
    """Two plates with a wall ring over each and a roof on top, one plank missing upstairs.

    The smallest build where a floor can have a hole in it and the course above that floor can be
    read as a plan, which is what the tie between the two channels needs.
    """
    grid = Grid()
    stone = BlockState("stone")
    planks = BlockState("oak_planks")
    for x in range(STOREY_SIDE):
        for z in range(STOREY_SIDE):
            grid.set_block(x, GROUND_Y, z, stone)
            grid.set_block(x, ROOF_Y, z, stone)
            if (x, z) != UPPER_HOLE:
                grid.set_block(x, UPPER_Y, z, planks)
            if x in (0, STOREY_SIDE - 1) or z in (0, STOREY_SIDE - 1):
                for y in WALL_COURSES:
                    grid.set_block(x, y, z, stone)
    return grid


def test_the_plan_of_the_lowest_level_is_the_golden(
    run_directory: RunFactory, golden: GoldenCheck
) -> None:
    """The step's done-condition, through the answer rather than through `plan` directly."""
    answer = plan_answer(hut(run_directory), level=1)

    golden("hut_plan_y01", answer.text)
    assert answer.context == ("level 1 of 1, plan_y01", "floor course plan_y00")


def test_no_level_means_the_lowest_one(run_directory: RunFactory) -> None:
    grid = hut(run_directory)

    assert plan_answer(grid) == plan_answer(grid, level=1)


def test_the_stats_of_both_fixtures_are_what_they_were(
    run_directory: RunFactory, golden: GoldenCheck
) -> None:
    for name, fixture in (("hut_query_stats", "hut"), ("gate_p1_query_stats", "gate_p1")):
        source = read_run(run_directory(fixture))
        golden(name, stats_answer(source.grid, origin=source.origin).text)


def test_a_build_with_no_storey_says_none_detected(run_directory: RunFactory) -> None:
    text = stats(read_run(run_directory("gate_p1")).grid).text

    assert "none detected" in text
    assert "level 1" not in text


def test_the_top_ten_section_appears_only_past_ten_materials() -> None:
    crowded_text = stats(crowded(CROWDED)).text
    narrow_text = stats(crowded(TOP_MATERIALS)).text

    heading = f"top {TOP_MATERIALS}"
    assert heading in crowded_text
    assert heading not in narrow_text
    rows = crowded_text.split(heading + "\n")[1].split("\n" + ORIENTED)[0].splitlines()
    assert len(rows) == TOP_MATERIALS
    assert rows[0].split()[0] == f"minecraft:stone_{CROWDED - 1:02d}"
    assert len(narrow_text.splitlines()) == len(crowded_text.splitlines()) - TOP_MATERIALS - 3


def test_the_full_histogram_is_always_printed() -> None:
    text = stats(crowded(CROWDED)).text

    assert f"materials   {CROWDED}" in text
    for index in range(CROWDED):
        assert f"minecraft:stone_{index:02d}" in text


def test_a_level_past_the_ones_that_exist_names_them(run_directory: RunFactory) -> None:
    with pytest.raises(UnknownLevel) as refused:
        plan_answer(hut(run_directory), level=2)

    said = str(refused.value)
    assert "level 1" in said
    assert "plan_y01" in said
    assert "plan_yNN" in said


def test_a_build_with_no_storey_refuses_and_points_at_a_raw_course(
    run_directory: RunFactory,
) -> None:
    with pytest.raises(UnknownLevel) as refused:
        plan_answer(read_run(run_directory("gate_p1")).grid)

    said = str(refused.value)
    assert "no storey was detected" in said
    assert "--view plan_yNN" in said
    assert "y 0 to 1" in said


def test_a_raw_course_is_drawn_by_its_view_name(
    run_directory: RunFactory, golden: GoldenCheck
) -> None:
    answer = plan_answer(hut(run_directory), view=f"plan_y{HUT_CUT_Y:02d}")

    golden("hut_plan_y04", answer.text)
    assert answer.context == (
        "plan_y04, a raw course and not a detected level",
        "floor course plan_y03",
    )


def test_the_lowest_course_points_at_no_floor_because_there_is_none(
    run_directory: RunFactory,
) -> None:
    """DP9: a name that draws nothing is worse than no name."""
    answer = plan_answer(hut(run_directory), view="plan_y00")

    assert answer.context == ("plan_y00, a raw course and not a detected level",)


def test_the_stats_row_counts_exactly_what_the_plan_marks() -> None:
    """One implementation and two channels, so the flag and the locator cannot drift (DP7)."""
    grid = two_storey()

    rows = _rows(stats(grid).text, LEVEL_ROW)

    assert len(rows) == len(STOREY_OPENINGS)
    for ordinal, (row, expected) in enumerate(zip(rows, STOREY_OPENINGS, strict=True), start=1):
        assert row.endswith(f", {expected} open")
        assert _marked(plan_answer(grid, level=ordinal).text) == expected


def test_the_table_holds_one_row_for_every_room_the_derivation_found() -> None:
    """The twin of the opening count's tie: two channels, one derivation, so no drift."""
    grid = two_storey()

    rows = _rows(stats(grid).text, ROOM_ROW)

    assert len(rows) == len(derive_rooms(grid).rooms)


def test_the_gate_house_reports_its_five_rooms_over_its_two_storeys(
    fixture_grid: GridFactory,
) -> None:
    text = stats(fixture_grid(CLEAN)).text

    assert len(_rows(text, LEVEL_ROW)) == GATE_LEVELS
    assert len(_rows(text, ROOM_ROW)) == GATE_ROOMS
    assert f"{GATE_LEVELS} storeys from {GATE_ROOMS} rooms" in text


def test_every_room_of_the_clean_twin_names_a_door_and_a_light(
    fixture_grid: GridFactory,
) -> None:
    for row in _rows(stats(fixture_grid(CLEAN)).text, ROOM_ROW):
        assert NO_DOORS not in row, row
        assert NO_LIGHTS not in row, row


def test_exactly_one_room_of_the_defect_twin_names_neither(fixture_grid: GridFactory) -> None:
    """A count and a shape, never a planted cell: the P2 gate's own rule."""
    rows = _rows(stats(fixture_grid(DEFECT_TWIN)).text, ROOM_ROW)

    assert len(rows) == GATE_ROOMS
    dark = [row for row in rows if NO_DOORS in row]
    assert len(dark) == 1
    assert NO_LIGHTS in dark[0]


def test_a_build_with_no_rooms_still_reports_the_signal_it_answered_on(
    run_directory: RunFactory,
) -> None:
    text = stats(read_run(run_directory("gate_p1")).grid).text

    assert _rows(text, SIGNAL_ROW)
    assert not _rows(text, ROOM_ROW)


def test_a_build_with_rooms_prints_no_signal_because_none_was_read(
    run_directory: RunFactory,
) -> None:
    """DP7: reporting a signal that decided nothing invites a reader to think it did."""
    text = stats(hut(run_directory)).text

    assert not _rows(text, SIGNAL_ROW)
    assert _rows(text, ROOM_ROW)


@pytest.mark.parametrize("view", ["top", "elev_n", "iso_045", "cut_y04"])
def test_a_view_that_is_not_a_plan_is_refused_by_name(run_directory: RunFactory, view: str) -> None:
    with pytest.raises(QueryError) as refused:
        plan_answer(hut(run_directory), view=view)

    said = str(refused.value)
    assert view in said
    assert "plan_yNN" in said
    assert "y 0 to 4" in said


def test_a_name_outside_the_grammar_is_refused_by_the_grammar(run_directory: RunFactory) -> None:
    """`parse_view` is the one reader of the grammar, so `query` inherits its refusals (DP6)."""
    with pytest.raises(ViewError):
        plan_answer(hut(run_directory), view="plan_y4")


def test_level_and_view_together_are_refused(run_directory: RunFactory) -> None:
    with pytest.raises(QueryError) as refused:
        plan_answer(hut(run_directory), level=1, view="plan_y04")

    assert "--level" in str(refused.value)
    assert "--view" in str(refused.value)


def test_a_placed_cell_gives_its_full_state(run_directory: RunFactory) -> None:
    answer = block_answer(hut(run_directory), *HUT_DOOR)

    assert answer.text.startswith("4 1 2  minecraft:oak_door[")
    assert "half=lower" in answer.text
    assert answer.context == ()


def test_an_empty_cell_inside_the_build_says_so(run_directory: RunFactory) -> None:
    assert block_answer(hut(run_directory), *HUT_AIR).text == "3 1 4  air (nothing is placed there)"


@pytest.mark.parametrize("cell", [HUT_OUTSIDE, (-1, 0, 0), (0, 5, 0)])
def test_a_cell_outside_the_build_names_the_span(
    run_directory: RunFactory, cell: tuple[int, int, int]
) -> None:
    answer = block_answer(hut(run_directory), *cell)

    assert "outside the build" in answer.text
    assert answer.text.endswith("x 0 to 8, y 0 to 4, z 0 to 9")


@pytest.mark.parametrize("ask", [plan_answer, stats])
def test_an_empty_build_is_refused_rather_than_drawn_blank(
    ask: Callable[[Grid], object],
) -> None:
    with pytest.raises(EmptyBuild):
        ask(Grid())


def test_the_oriented_section_names_every_way_a_material_points(
    run_directory: RunFactory,
) -> None:
    """DP3: the only channel in which a block facing the wrong way announces itself at build
    level, because the histogram above it counts by name with properties dropped."""
    text = stats(hut(run_directory)).text

    heading, *rows = text.split(ORIENTED)[1].splitlines()

    assert heading.split() == ["1", "of", "7", "materials,", f"{HUT_STAIR_FACINGS}", "states"]
    assert len(rows) == HUT_STAIR_FACINGS
    assert all(row.split()[0].startswith("minecraft:oak_stairs[facing=") for row in rows)
    assert sum(int(row.split()[1]) for row in rows) == 32


def test_the_oriented_section_goes_last_and_moves_no_row_above_it(
    run_directory: RunFactory,
) -> None:
    """DP6: every existing row keeps its position, so the goldens change by addition only."""
    lines = stats(hut(run_directory)).text.splitlines()

    assert lines[len(lines) - HUT_STAIR_FACINGS - 1].startswith(ORIENTED)


def test_a_build_where_nothing_points_two_ways_still_prints_the_heading() -> None:
    text = stats(crowded(CROWDED)).text

    assert text.splitlines()[-1].split() == [
        ORIENTED,
        "0",
        "of",
        f"{CROWDED}",
        "materials,",
        "0",
        "states",
    ]


def test_all_three_tables_count_in_the_same_column(run_directory: RunFactory) -> None:
    """DP8: one number, imported rather than redeclared, so the tables cannot drift."""
    grid = hut(run_directory)
    text = stats(grid).text
    legend = [line for line in plan_answer(grid, level=1).text.splitlines() if "minecraft:" in line]
    histogram = [line for line in text.split(ORIENTED)[0].splitlines() if "minecraft:" in line]
    tally = [line for line in text.split(ORIENTED)[1].splitlines() if "minecraft:" in line]

    assert _count_width(legend) == _count_width(histogram) == _count_width(tally) == COUNT_COLUMN


def _marked(drawing: str) -> int:
    """How many cells the drawn grid marks, counted off the picture and not off the legend."""
    return sum(line.count(FLOOR_CHARACTER) for line in drawing.split(LEGEND)[0].splitlines())


def _count_width(rows: list[str]) -> int:
    """How wide the right-aligned count field is: what is left of the longest-named row after it."""
    widest = max(rows, key=_name_ends)
    return len(widest) - _name_ends(widest)


def _name_ends(row: str) -> int:
    return row.index(" ", row.index("minecraft:"))


def _rows(text: str, prefix: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith(prefix)]
