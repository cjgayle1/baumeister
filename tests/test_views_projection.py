"""The step's done-condition: exact text goldens over both fixtures (D13).

A golden catches what a unit test cannot, which is the whole shape of a drawing. The handedness
and frame tests catch what a golden cannot, which is why it has that shape: a depth scan running
the wrong way still produces a plausible-looking elevation, and only two materials on one sight
line read from both ends tell the two apart.
"""

from collections.abc import Callable

import pytest

from baumeister.block import BlockState
from baumeister.grid import AIR, Grid
from baumeister.views import (
    ALPHABET,
    OVERFLOW_CHARACTER,
    EmptyBuild,
    Projection,
    Side,
    clip_below,
    clip_half,
    elevation,
    plan,
)

GridFactory = Callable[[str], Grid]
GoldenCheck = Callable[[str, str], None]

NEAR = BlockState("stone")
FAR = BlockState("oak_planks")
CORNER = BlockState("glass")

HUT_CUT_Y = 4
HUT_SECTION_Z = 3
GATE_SECTION_Z = 9
LEGEND_COUNT_WIDTH = 10

SIDES = (Side.NORTH, Side.SOUTH, Side.EAST, Side.WEST)


def two_deep() -> Grid:
    """One sight line with a different material at each end, on the z axis."""
    grid = Grid()
    grid.set_block(0, 0, 0, NEAR)
    grid.set_block(0, 0, 4, FAR)
    return grid


def cornered() -> Grid:
    """A 4 by 3 by 5 box with a marker at its minimum corner and a filler at its maximum one."""
    grid = Grid()
    grid.set_block(0, 0, 0, NEAR)
    grid.set_block(3, 2, 4, CORNER)
    return grid


def test_the_huts_plans_are_what_they_were(fixture_grid: GridFactory, golden: GoldenCheck) -> None:
    hut = fixture_grid("hut")

    golden("hut_plan_y01", plan(hut, 1).as_text())
    golden("hut_plan_y04", plan(hut, HUT_CUT_Y).as_text())


def test_the_huts_four_faces_are_what_they_were(
    fixture_grid: GridFactory, golden: GoldenCheck
) -> None:
    hut = fixture_grid("hut")

    for side in SIDES:
        golden(f"hut_elev_{side.value}", elevation(hut, side).as_text())


def test_the_huts_cutaway_and_section_are_what_they_were(
    fixture_grid: GridFactory, golden: GoldenCheck
) -> None:
    hut = fixture_grid("hut")
    frame = hut.bounds()

    cutaway = elevation(clip_below(hut, HUT_CUT_Y), Side.SOUTH, frame=frame)
    section = elevation(clip_half(hut, Side.SOUTH, HUT_SECTION_Z), Side.SOUTH, frame=frame)

    golden("hut_cut_y04_elev_s", cutaway.as_text())
    golden("hut_sec_z05_s_elev_s", section.as_text())


def test_a_cutaway_drawn_in_its_own_bounds_is_a_smaller_picture(
    fixture_grid: GridFactory, golden: GoldenCheck
) -> None:
    cutaway = clip_below(fixture_grid("hut"), HUT_CUT_Y)

    drawn = plan(cutaway, 1)

    assert (len(drawn.columns), len(drawn.rows)) == (7, 9)
    golden("hut_cut_y04_plan_y01_own_frame", drawn.as_text())


def test_the_gate_fixture_draws_flat(fixture_grid: GridFactory, golden: GoldenCheck) -> None:
    gate = fixture_grid("gate_p1")

    golden("gate_p1_plan_y00", plan(gate, 0).as_text())
    golden("gate_p1_plan_y01", plan(gate, 1).as_text())
    for side in SIDES:
        golden(f"gate_p1_elev_{side.value}", elevation(gate, side).as_text())
    golden(
        "gate_p1_sec_z09_s_elev_s",
        elevation(
            clip_half(gate, Side.SOUTH, GATE_SECTION_Z), Side.SOUTH, frame=gate.bounds()
        ).as_text(),
    )


def test_a_plan_reads_the_course_it_was_asked_for() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, NEAR)
    grid.set_block(0, 1, 0, FAR)

    assert plan(grid, 0).cells == ((NEAR,),)
    assert plan(grid, 1).cells == ((FAR,),)


def test_an_elevation_shows_the_nearest_cell_and_not_the_farthest() -> None:
    grid = two_deep()

    assert elevation(grid, Side.NORTH).cells == ((NEAR,),)
    assert elevation(grid, Side.SOUTH).cells == ((FAR,),)


def test_an_elevation_puts_east_where_the_camera_says_it_is() -> None:
    grid = cornered()

    assert elevation(grid, Side.SOUTH).columns == (0, 1, 2, 3)
    assert elevation(grid, Side.NORTH).columns == (3, 2, 1, 0)
    assert elevation(grid, Side.WEST).columns == (0, 1, 2, 3, 4)
    assert elevation(grid, Side.EAST).columns == (4, 3, 2, 1, 0)

    assert _marked(elevation(grid, Side.SOUTH)) == (2, 0)
    assert _marked(elevation(grid, Side.NORTH)) == (2, 3)
    assert _marked(elevation(grid, Side.WEST)) == (2, 0)
    assert _marked(elevation(grid, Side.EAST)) == (2, 4)


def test_the_rows_of_an_elevation_run_down_from_the_top() -> None:
    grid = cornered()

    assert elevation(grid, Side.SOUTH).rows == (2, 1, 0)
    assert plan(grid, 0).rows == (0, 1, 2, 3, 4)


def test_a_frame_makes_a_clipped_grid_overlay_the_whole_build(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")
    frame = hut.bounds()
    whole = elevation(hut, Side.SOUTH)

    framed = elevation(clip_below(hut, HUT_CUT_Y), Side.SOUTH, frame=frame)
    loose = elevation(clip_below(hut, HUT_CUT_Y), Side.SOUTH)

    assert (framed.columns, framed.rows) == (whole.columns, whole.rows)
    assert (loose.columns, loose.rows) != (whole.columns, whole.rows)


def test_states_are_ascending_and_counts_cover_every_placed_cell(
    fixture_grid: GridFactory,
) -> None:
    """`counts` keys on the shown state, which is what the letters key on; `materials` does not,
    which is what the diagram colours by. The hut's door carries a facing, so the two differ."""
    drawn = plan(fixture_grid("hut"), 1)

    counts = drawn.counts()

    assert list(counts) == sorted(counts)
    assert drawn.states() == tuple(counts)
    assert drawn.materials() != drawn.states()
    assert list(drawn.materials()) == sorted(drawn.materials())
    assert sum(counts.values()) == sum(
        1 for row in drawn.cells for state in row if state.name != AIR.name
    )


def test_the_ruler_carries_the_real_coordinates(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")

    south = elevation(hut, Side.SOUTH).as_text().splitlines()
    north = elevation(hut, Side.NORTH).as_text().splitlines()

    assert south[3] == "    012345678"
    assert north[3] == "    876543210"


def test_a_coordinate_past_two_digits_widens_the_ruler() -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 100, 0, 0, NEAR)

    lines = plan(grid, 0).as_text().splitlines()

    assert lines[2].endswith("0" * 100 + "1")
    assert lines[3].endswith("9" * 10 + "0")
    assert lines[4].endswith("0123456789" + "0")


def test_past_the_alphabet_the_rest_of_the_materials_share_one_character() -> None:
    names = tuple(f"minecraft:m{index:03d}" for index in range(len(ALPHABET) + 1))
    drawn = Projection(
        name="synthetic",
        cells=(tuple(BlockState(name) for name in names),),
        columns=tuple(range(len(names))),
        rows=(0,),
        horizontal="x east",
        vertical="z south",
    )

    lines = drawn.as_text().splitlines()

    assert lines[4].endswith(ALPHABET + OVERFLOW_CHARACTER)
    assert lines[-1] == f"  {OVERFLOW_CHARACTER}  {names[-1]}{1:>{LEGEND_COUNT_WIDTH}d}"


def test_a_projection_over_nothing_is_refused() -> None:
    with pytest.raises(EmptyBuild):
        plan(Grid(), 0)
    with pytest.raises(EmptyBuild):
        elevation(Grid(), Side.SOUTH)


def test_a_grid_clipped_down_to_nothing_still_draws_inside_a_frame() -> None:
    grid = two_deep()

    drawn = elevation(clip_below(grid, 0), Side.SOUTH, frame=grid.bounds())

    assert drawn.cells == ((AIR,),)


def _marked(drawn: Projection) -> tuple[int, int]:
    """Where the marker sits in a projection: its row index and its column index."""
    for row, cells in enumerate(drawn.cells):
        for column, state in enumerate(cells):
            if state.name == NEAR.name:
                return (row, column)
    raise AssertionError("the marker is not in the projection")
