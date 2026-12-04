"""What the two dressed-opening techniques guarantee about the grid they wrote.

The spread is a hole in each of the four walls of one shell, one by one, two by two and three by
two, and one at negative coordinates; a band on each wall with and without a reserved bay. No
property-testing library is installed and none is being added, so a property here is a loop over
that spread, as `tests/test_api_openings.py` states its own.

The expected cells are computed here with the early cottage author's own arithmetic, a step on
`outward` and an `abs()` on the along direction, and never through `Face`, so the geometry table
is held against an independent reading of the same idea. The equivalence case goes further and
runs the author's helper from `fixtures/cottage_early.py` beside the technique on the same hole.

The `paste`-marked pair at the bottom is where the game is asked whether the finalizer's pane
sides survive logs, slabs and trapdoors as neighbours, which no earlier case has pasted.
"""

import random
from collections.abc import Iterable
from typing import Final, NamedTuple

import pytest

import baumeister.api as api
from baumeister.api.materials import MaterialSet
from baumeister.api.openings import BadOpening, offsets
from baumeister.api.region import Direction, Region
from baumeister.api.techniques.openings import framed_opening, window_row
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.drop import DATA_VERSION
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from baumeister.schematic import Size, relative_cells
from fixtures import cottage_early
from fixtures.paste import GROUND_Y, PasteSession, mismatches

SHELL: Final = Region.sized((0, 0, 0), width=13, height=5, length=9)


class Hole(NamedTuple):
    region: Region
    outward: Direction


HOLES: Final = (
    Hole(Region.corners((5, 1, 8), (6, 2, 8)), Direction.SOUTH),
    Hole(Region.corners((3, 1, 0), (3, 1, 0)), Direction.NORTH),
    Hole(Region.corners((12, 1, 3), (12, 2, 5)), Direction.EAST),
    Hole(Region.corners((0, 2, 4), (0, 3, 4)), Direction.WEST),
    Hole(Region.corners((-7, -3, -9), (-6, -2, -9)), Direction.NORTH),
)
"""A two by two, a single cell, a three-light, a one-wide two-tall, and one below the origin,
each in a different wall of the shell so all four `outward` values are crossed with a shape."""

BANDS: Final = (
    Hole(Region.corners((0, 1, 8), (12, 2, 8)), Direction.SOUTH),
    Hole(Region.corners((0, 1, 0), (12, 2, 0)), Direction.NORTH),
    Hole(Region.corners((12, 1, 0), (12, 2, 8)), Direction.EAST),
    Hole(Region.corners((0, 1, 0), (0, 2, 8)), Direction.WEST),
    Hole(Region.corners((-9, -3, -9), (-1, -2, -9)), Direction.NORTH),
)
"""One band per wall at the same two courses, and one below the origin."""

FRAME: Final = MaterialSet.of("dark_oak_log", secondary="cobblestone_slab")
STONE_FRAME: Final = MaterialSet.of("stone_bricks", secondary="stone_bricks")
SHUTTER: Final = "spruce_trapdoor"
WEIGHTED: Final = MaterialSet.of(
    ["dark_oak_log", "spruce_log"], secondary=["cobblestone_slab", "stone_brick_slab"]
)
SEEDS: Final = tuple(range(10))

ORIENTATION: Final = frozenset({"axis", "type", "facing", "open", "half"})
"""The states a frame owns, which is where the technique may differ from the author's helper."""


class Built(NamedTuple):
    grid: Grid
    b: BuildContext


def built(seed: int = 0) -> Built:
    grid = Grid()
    return Built(grid, BuildContext(grid, random.Random(seed), default_registry()))


def placed(grid: Grid) -> dict[Cell, BlockState]:
    return dict(grid.blocks())


def labelled(grid: Grid) -> dict[Cell, str | None]:
    return {Cell(event.x, event.y, event.z): event.label for event in grid.events}


def along_of(outward: Direction) -> str:
    return "x" if outward in (Direction.NORTH, Direction.SOUTH) else "z"


def shifted(cell: Cell, outward: Direction, steps: int = 1) -> Cell:
    dx, _, dz = outward.step
    return Cell(cell.x + dx * steps, cell.y, cell.z + dz * steps)


def line(low: Cell, high: Cell) -> set[Cell]:
    return set(Region.corners(low, high).cells())


class Parts(NamedTuple):
    """Where each part of a frame lands, worked out with the author's step arithmetic."""

    glazing: set[Cell]
    jambs: set[Cell]
    lintel: set[Cell]
    sill: set[Cell]
    shutters: set[Cell]
    box: Region

    def all(self) -> set[Cell]:
        return self.glazing | self.jambs | self.lintel | self.sill | self.shutters


def parts_of(hole: Hole) -> Parts:
    region, outward = hole
    ax, az = (1, 0) if along_of(outward) == "x" else (0, 1)
    lo, hi = region.min, region.max
    near = Cell(lo.x - ax, lo.y, lo.z - az)
    far = Cell(hi.x + ax, hi.y, hi.z + az)
    jambs = line(near, Cell(near.x, hi.y, near.z)) | line(Cell(far.x, lo.y, far.z), far)
    lintel = line(Cell(near.x, hi.y + 1, near.z), Cell(far.x, hi.y + 1, far.z))
    sill = {
        shifted(cell, outward)
        for cell in line(Cell(near.x, lo.y - 1, near.z), Cell(far.x, lo.y - 1, far.z))
    }
    shutters = {shifted(cell, outward) for cell in jambs}
    box = Region.corners(
        Cell(near.x, lo.y - 1, near.z), shifted(Cell(far.x, hi.y + 1, far.z), outward)
    )
    return Parts(set(region.cells()), jambs, lintel, sill, shutters, box)


@pytest.mark.parametrize("hole", HOLES, ids=lambda hole: str(hole.outward))
def test_a_framed_opening_puts_every_part_at_its_cell_and_nothing_inward(hole: Hole) -> None:
    place = built()
    expected = parts_of(hole)

    written = framed_opening(place.b, hole.region, FRAME, outward=hole.outward, shutters=SHUTTER)

    cells = placed(place.grid)
    labels = labelled(place.grid)
    assert set(cells) == expected.all()
    assert written == expected.box
    assert all(labels[cell] == "window" for cell in expected.glazing)
    assert all(labels[cell] == "pillar" for cell in expected.jambs)
    assert all(labels[cell] == "beam" for cell in expected.lintel | expected.sill)
    assert all(labels[cell] == "place" for cell in expected.shutters)
    assert all(cell in written for cell in cells)


@pytest.mark.parametrize("hole", HOLES, ids=lambda hole: str(hole.outward))
def test_without_shutters_the_frame_is_the_same_and_the_reach_is_still_returned(
    hole: Hole,
) -> None:
    place = built()
    expected = parts_of(hole)

    written = framed_opening(place.b, hole.region, FRAME, outward=hole.outward)

    assert set(placed(place.grid)) == expected.all() - expected.shutters
    assert written == expected.box


@pytest.mark.parametrize("hole", HOLES, ids=lambda hole: str(hole.outward))
def test_glazing_none_leaves_the_hole_alone_and_frames_it(hole: Hole) -> None:
    place = built()
    expected = parts_of(hole)

    framed_opening(place.b, hole.region, FRAME, outward=hole.outward, glazing=None)

    cells = set(placed(place.grid))
    assert not cells & expected.glazing
    assert cells == expected.jambs | expected.lintel | expected.sill


@pytest.mark.parametrize("hole", HOLES, ids=lambda hole: str(hole.outward))
def test_sill_false_leaves_the_course_under_the_hole_untouched(hole: Hole) -> None:
    """A sill is right under a window and at a front door and wrong in the middle of a room,
    where it stands a slab up in the floor. Nothing lints it, so this is the cell-level pair."""
    place = built()
    expected = parts_of(hole)

    written = framed_opening(place.b, hole.region, FRAME, outward=hole.outward, sill=False)

    cells = set(placed(place.grid))
    assert not cells & expected.sill
    assert cells == expected.all() - expected.sill - expected.shutters
    assert written == expected.box


@pytest.mark.parametrize("hole", HOLES, ids=lambda hole: str(hole.outward))
def test_a_frame_writes_the_orientation_states_it_owns(hole: Hole) -> None:
    place = built()
    expected = parts_of(hole)

    framed_opening(place.b, hole.region, FRAME, outward=hole.outward, shutters=SHUTTER)

    cells = placed(place.grid)
    for cell in expected.lintel:
        assert cells[cell] == BlockState.parse(f"dark_oak_log[axis={along_of(hole.outward)}]")
    for cell in expected.jambs:
        assert cells[cell] == BlockState.parse("dark_oak_log[axis=y]")
    for cell in expected.sill:
        assert cells[cell] == BlockState.parse("cobblestone_slab[type=top]")
    for cell in expected.shutters:
        assert cells[cell] == BlockState.parse(f"spruce_trapdoor[facing={hole.outward},open=true]")
    for cell in expected.glazing:
        assert cells[cell] == BlockState("glass_pane")


def test_a_full_block_frame_carries_none_of_the_orientation_properties() -> None:
    place = built()
    hole = HOLES[0]

    framed_opening(place.b, hole.region, STONE_FRAME, outward=hole.outward, shutters="oak_fence")

    for cell, state in placed(place.grid).items():
        if cell in parts_of(hole).glazing:
            continue
        assert state.properties == (), (cell, state)


def test_an_orientation_written_into_the_block_string_is_overridden() -> None:
    place = built()
    hole = HOLES[0]
    expected = parts_of(hole)
    written = MaterialSet.of("dark_oak_log[axis=z]", secondary="cobblestone_slab[type=bottom]")

    framed_opening(
        place.b,
        hole.region,
        written,
        outward=hole.outward,
        shutters="spruce_trapdoor[facing=north,open=false]",
    )

    cells = placed(place.grid)
    assert all(cells[cell].get("axis") == "x" for cell in expected.lintel)
    assert all(cells[cell].get("axis") == "y" for cell in expected.jambs)
    assert all(cells[cell].get("type") == "top" for cell in expected.sill)
    assert all(cells[cell].get("facing") == "south" for cell in expected.shutters)
    assert all(cells[cell].get("open") == "true" for cell in expected.shutters)


def test_the_technique_hides_the_early_cottage_authors_helper() -> None:
    """The author's `opening` on the same hole: the technique's cells are a superset with the same
    block at every cell the helper wrote, the extra cells are exactly the two jamb columns, and
    the states agree everywhere except the orientation the technique owns, because the helper's
    lintel carried the block's default grain and the technique lays it along the opening."""
    hole = Region.corners((2, 3, 8), (3, 4, 8))
    theirs = built()
    ours = built()
    equivalent = MaterialSet.of(cottage_early.TIMBER, secondary="cobblestone_slab")

    cottage_early.opening(theirs.b, hole, outward=Direction.SOUTH, along=Direction.EAST)
    framed_opening(ours.b, hole, equivalent, outward=Direction.SOUTH, shutters=SHUTTER)

    helper = placed(theirs.grid)
    technique = placed(ours.grid)
    registry = default_registry()
    assert set(technique) - set(helper) == parts_of(Hole(hole, Direction.SOUTH)).jambs
    for cell, state in helper.items():
        assert technique[cell].name == state.name, cell
        mine = registry.complete(technique[cell]).as_dict()
        yours = registry.complete(state).as_dict()
        differing = {key for key in mine | yours if mine.get(key) != yours.get(key)}
        assert differing <= ORIENTATION, (cell, differing)


@pytest.mark.parametrize("seed", SEEDS)
def test_a_weighted_frame_is_seeded_and_every_part_still_lands_in_place(seed: int) -> None:
    hole = HOLES[2]

    def run(at: int) -> dict[Cell, BlockState]:
        place = built(at)
        framed_opening(place.b, hole.region, WEIGHTED, outward=hole.outward, shutters=SHUTTER)
        return placed(place.grid)

    first = run(seed)
    assert set(first) == parts_of(hole).all()
    assert first == run(seed)
    assert any(first != run(other) for other in SEEDS if other != seed)


def test_a_region_thick_on_the_outward_axis_is_refused_naming_the_size() -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        framed_opening(place.b, SHELL, FRAME, outward=Direction.SOUTH)

    assert str(SHELL.size) in str(caught.value)
    assert "thick on z" in str(caught.value)


@pytest.mark.parametrize("outward", [Direction.UP, Direction.DOWN])
def test_an_opening_looking_up_or_down_is_refused_naming_the_direction(
    outward: Direction,
) -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        framed_opening(place.b, HOLES[0].region, FRAME, outward=outward)

    assert str(outward) in str(caught.value)


def positions(regions: Iterable[Region], axis: str) -> list[int]:
    return [getattr(region.min, axis) for region in regions]


def span_on(region: Region, axis: str) -> tuple[int, int]:
    return (region.min.x, region.max.x) if axis == "x" else (region.min.z, region.max.z)


@pytest.mark.parametrize("band", BANDS, ids=lambda band: str(band.outward))
@pytest.mark.parametrize(("width", "gap", "margin"), [(1, 2, 1), (2, 1, 0), (1, 0, 2)])
def test_a_window_row_with_no_bay_lays_out_as_offsets_says(
    band: Hole, width: int, gap: int, margin: int
) -> None:
    place = built()
    axis = along_of(band.outward)
    low, high = span_on(band.region, axis)

    holes = window_row(
        place.b, band.region, FRAME, outward=band.outward, width=width, gap=gap, margin=margin
    )

    expected = [low + offset for offset in offsets(high - low + 1, width, gap + 2, margin + 1)]
    assert positions(holes, axis) == expected
    labels = labelled(place.grid)
    for hole in holes:
        assert hole.min.y == band.region.min.y and hole.max.y == band.region.max.y
        assert span_on(hole, axis)[1] - span_on(hole, axis)[0] + 1 == width
        assert all(labels[cell] == "window" for cell in hole.cells())
        parts = parts_of(Hole(hole, band.outward))
        assert all(labels[cell] == "pillar" for cell in parts.jambs)
        assert all(labels[cell] == "beam" for cell in parts.lintel | parts.sill)


def bay_in(band: Hole) -> Region:
    """A door bay three cells wide at the middle of the band's run, in the band's own wall."""
    axis = along_of(band.outward)
    low, high = span_on(band.region, axis)
    middle = (low + high) // 2
    if axis == "x":
        return Region.corners(
            (middle - 1, band.region.min.y, band.region.min.z),
            (middle + 1, band.region.max.y, band.region.min.z),
        )
    return Region.corners(
        (band.region.min.x, band.region.min.y, middle - 1),
        (band.region.min.x, band.region.max.y, middle + 1),
    )


@pytest.mark.parametrize("band", BANDS, ids=lambda band: str(band.outward))
def test_a_window_row_keeps_clear_of_the_bay_and_centres_each_run_on_its_own(
    band: Hole,
) -> None:
    place = built()
    axis = along_of(band.outward)
    bay = bay_in(band)
    bay_low, bay_high = span_on(bay, axis)
    low, high = span_on(band.region, axis)

    holes = window_row(
        place.b, band.region, FRAME, outward=band.outward, reserve=bay, margin=0, shutters=SHUTTER
    )

    assert len(holes) == 2
    for cell in placed(place.grid):
        if band.region.min.y <= cell.y <= band.region.max.y:
            assert not bay_low <= getattr(cell, axis) <= bay_high, cell
    before, after = holes
    assert (span_on(before, axis)[0] - low) == (high - span_on(after, axis)[1])
    assert positions(holes, axis) == sorted(positions(holes, axis))


NORTH_BAND: Final = Region.corners((0, 2, 0), (12, 3, 0))
WOODSTORE: Final = Region.corners((4, 1, 0), (8, 4, 0))
"""The gate author's own north wall: a woodstore in the middle wanting a window each side of it,
which is the wall it gave up on and placed two `framed_opening` calls by hand for."""


def test_the_authors_north_wall_gets_a_window_each_side_of_the_woodstore() -> None:
    place = built()

    holes = window_row(
        place.b,
        NORTH_BAND,
        FRAME,
        outward=Direction.NORTH,
        reserve=[WOODSTORE],
        width=2,
        margin=0,
    )

    assert [span_on(hole, "x") for hole in holes] == [(1, 2), (10, 11)]
    for hole in holes:
        assert (hole.min.y, hole.max.y) == (NORTH_BAND.min.y, NORTH_BAND.max.y)
    for cell in placed(place.grid):
        assert not WOODSTORE.min.x <= cell.x <= WOODSTORE.max.x, cell


def test_two_bays_in_one_band_leave_three_stretches_each_centred_on_its_own() -> None:
    place = built()
    band = BANDS[0].region
    left = Region.corners((3, 1, 8), (4, 2, 8))
    right = Region.corners((8, 1, 8), (9, 2, 8))

    holes = window_row(
        place.b, band, FRAME, outward=Direction.SOUTH, reserve=(left, right), margin=0
    )

    assert positions(holes, "x") == [1, 6, 11]


def test_one_bay_spelled_as_a_region_and_as_a_list_lay_out_the_same_row() -> None:
    bay = bay_in(BANDS[0])

    def run(reserve: Region | list[Region]) -> tuple[Region, ...]:
        place = built()
        return window_row(
            place.b, BANDS[0].region, FRAME, outward=BANDS[0].outward, reserve=reserve, margin=0
        )

    assert run(bay) == run([bay])


def test_a_stretch_too_short_for_an_opening_is_refused_naming_it_and_the_bay_beside_it() -> None:
    place = built()

    with pytest.raises(BadOpening) as caught:
        window_row(place.b, NORTH_BAND, FRAME, outward=Direction.NORTH, reserve=[WOODSTORE])

    message = str(caught.value)
    assert "4-cell run from x = 0 to 3" in message
    assert f"west of the bay {WOODSTORE.size} at {tuple(WOODSTORE.min)}" in message
    assert "grow the bay to the wall's end" in message


def test_a_bay_grown_to_the_walls_end_leaves_no_stretch_there_and_is_not_refused() -> None:
    place = built()
    band = BANDS[0].region
    bay = Region.corners((6, 1, 8), (12, 2, 8))

    holes = window_row(place.b, band, FRAME, outward=Direction.SOUTH, reserve=bay)

    assert positions(holes, "x") == [2]


def test_a_band_every_cell_of_which_is_reserved_is_refused() -> None:
    place = built()
    band = BANDS[0].region

    with pytest.raises(BadOpening) as caught:
        window_row(place.b, band, FRAME, outward=Direction.SOUTH, reserve=band)

    assert "inside a reserved bay" in str(caught.value)
    assert str(band.size) in str(caught.value)


def test_a_window_row_returns_what_a_window_grid_would_for_the_same_openings() -> None:
    """The two values are interchangeable: a hole region each, in the order written."""
    band = BANDS[0]
    place = built()

    holes = window_row(place.b, band.region, FRAME, outward=band.outward, gap=3, margin=2)

    for hole in holes:
        assert set(hole.cells()) <= set(placed(place.grid))
        assert hole.length == 1


def test_a_bay_that_is_not_in_the_wall_is_refused() -> None:
    place = built()
    band = BANDS[0]
    elsewhere = Region.corners((5, 1, 0), (7, 2, 0))

    with pytest.raises(BadOpening) as caught:
        window_row(place.b, band.region, FRAME, outward=band.outward, reserve=elsewhere)

    assert "not in this wall" in str(caught.value)
    assert str(elsewhere.size) in str(caught.value)


def test_a_band_that_holds_no_frame_in_any_run_is_refused_naming_the_band_and_the_bay() -> None:
    place = built()
    band = Region.corners((0, 1, 8), (6, 2, 8))
    bay = Region.corners((2, 1, 8), (4, 2, 8))

    with pytest.raises(BadOpening) as caught:
        window_row(place.b, band, FRAME, outward=Direction.SOUTH, reserve=bay)

    message = str(caught.value)
    assert str(band.size) in message
    assert str(bay.size) in message
    assert "1 by 2" in message


@pytest.mark.parametrize(
    ("name", "shape"),
    [("width", (0, 2, 1)), ("gap", (1, -1, 1)), ("margin", (1, 2, -1))],
)
def test_a_row_shape_that_cannot_be_laid_out_is_refused_naming_the_value(
    name: str, shape: tuple[int, int, int]
) -> None:
    place = built()
    width, gap, margin = shape

    with pytest.raises(BadOpening) as caught:
        window_row(
            place.b,
            BANDS[0].region,
            FRAME,
            outward=Direction.SOUTH,
            width=width,
            gap=gap,
            margin=margin,
        )

    assert name in str(caught.value)


FRAMED_WALL: Final = Region.corners((0, 0, 0), (8, 4, 0))
FRAMED_HOLE: Final = Region.corners((3, 1, 0), (4, 2, 0))
T1_CORNER: Final = Cell(2728, GROUND_Y, 1000)
T2_CORNER: Final = Cell(2792, GROUND_Y, 1000)


def framed_opening_in_a_wall() -> Grid:
    """A cobblestone wall with a framed, shuttered opening: panes beside logs, a slab under
    them and trapdoors off the face, which is the neighbour set no earlier case has pasted."""
    place = built()
    place.b.fill(
        FRAMED_WALL.min.x,
        FRAMED_WALL.min.y,
        FRAMED_WALL.min.z,
        FRAMED_WALL.max.x,
        FRAMED_WALL.max.y,
        FRAMED_WALL.max.z,
        "cobblestone",
    )
    framed_opening(place.b, FRAMED_HOLE, FRAME, outward=Direction.SOUTH, shutters=SHUTTER)
    return place.grid


@pytest.mark.paste
def test_t1_a_wall_with_a_framed_opening_reads_back_as_written(
    paste_session: PasteSession,
) -> None:
    settled = finalize(framed_opening_in_a_wall())
    bounds = settled.bounds()
    assert bounds is not None

    read = paste_session.paste(settled, T1_CORNER, "techniques-framed-opening")

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(settled)


@pytest.mark.paste
def test_t2_the_game_connects_placed_panes_in_a_frame_as_the_finalizer_does(
    paste_session: PasteSession,
) -> None:
    grid = framed_opening_in_a_wall()

    read = paste_session.place(grid, T2_CORNER, "techniques-framed-opening-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


def test_both_techniques_are_exported_from_the_api_under_their_own_names() -> None:
    for name in ("framed_opening", "window_row"):
        assert name in api.__all__
        assert getattr(api, name).__name__ == name
        assert api.entry(name).kind is api.Kind.TECHNIQUE
