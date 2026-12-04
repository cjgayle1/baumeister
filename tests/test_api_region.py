"""What a Region guarantees, stated over a hand-built spread of boxes.

The spread is the shapes a primitive will actually meet: a cube, a slab one cell thick on each
axis in turn, a long thin run, a box at negative coordinates and a single cell. No property
testing library is installed and none is being added, so a property here is a loop over that
spread, the way `tests/test_views_floors.py` and `tests/test_finalize_stairs.py` state theirs.

The faces, edges and corner lines are what step 2's wall, frame and pillar will be written
against, so each of them is proved as a shape rather than as a pair of coordinates.
"""

import pytest

from baumeister.api.errors import BadRegion, EmptyRegion
from baumeister.api.region import HORIZONTAL, Direction, Region
from baumeister.block import BlockState
from baumeister.grid import Bounds, Cell, Grid

CUBE = Region.sized((0, 0, 0), width=5, height=5, length=5)
FLAT_X = Region.sized((0, 0, 0), width=1, height=4, length=4)
FLAT_Y = Region.sized((0, 0, 0), width=4, height=1, length=4)
FLAT_Z = Region.sized((0, 0, 0), width=4, height=4, length=1)
RUN = Region.sized((2, 7, -3), width=20, height=1, length=1)
NEGATIVE = Region.corners((-5, -3, -9), (-1, -1, -4))
SINGLE = Region.sized((3, 4, 5), width=1, height=1, length=1)

SPREAD = (CUBE, FLAT_X, FLAT_Y, FLAT_Z, RUN, NEGATIVE, SINGLE)
"""Every shape a primitive has to survive, thin ones included."""

ROOMY = (CUBE, NEGATIVE)
"""The boxes at least three cells on every axis, which is what a shell needs to exist."""


def test_corners_normalize_whichever_order_they_come_in() -> None:
    first = Region.corners((4, 9, -2), (0, 0, 5))
    second = Region.corners((0, 9, 5), (4, 0, -2))

    assert first == second
    assert first.min == Cell(0, 0, -2)
    assert first.max == Cell(4, 9, 5)


def test_sized_places_the_origin_at_the_minimum_corner() -> None:
    region = Region.sized((10, -4, 7), width=3, height=2, length=6)

    assert region.min == Cell(10, -4, 7)
    assert region.max == Cell(12, -3, 12)
    assert region.size == (3, 2, 6)


@pytest.mark.parametrize(
    ("width", "height", "length"),
    [(0, 1, 1), (1, 0, 1), (1, 1, 0), (-2, 1, 1)],
)
def test_a_size_below_one_is_refused_naming_the_value(width: int, height: int, length: int) -> None:
    with pytest.raises(BadRegion) as caught:
        Region.sized((0, 0, 0), width=width, height=height, length=length)

    assert str(min(width, height, length)) in str(caught.value)


def test_a_box_built_backwards_by_hand_is_refused() -> None:
    with pytest.raises(BadRegion):
        Region(min=Cell(0, 0, 0), max=Cell(-1, 0, 0))


def test_of_lifts_a_grids_bounds() -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 2, 1, 3, BlockState("stone"))
    bounds = grid.bounds()
    assert isinstance(bounds, Bounds)

    region = Region.of(bounds)

    assert (region.min, region.max) == (bounds.min, bounds.max)
    assert region.size == bounds.size


def test_the_three_sizes_multiply_to_the_volume() -> None:
    for region in SPREAD:
        width, height, length = region.size
        assert (region.width, region.height, region.length) == (width, height, length)
        assert region.volume == width * height * length


def test_cells_yield_the_whole_box_in_grid_order() -> None:
    for region in SPREAD:
        cells = list(region.cells())

        assert len(cells) == region.volume
        assert len(set(cells)) == region.volume
        assert cells == sorted(cells, key=lambda cell: (cell.y, cell.z, cell.x))
        assert all(cell in region for cell in cells)


def test_cells_come_out_in_the_order_the_grid_hands_them_back() -> None:
    grid = Grid()
    for cell in CUBE.cells():
        grid.set_block(cell.x, cell.y, cell.z, BlockState("stone"))

    assert [cell for cell, _ in grid.blocks()] == list(CUBE.cells())


def test_contains_is_false_just_outside_every_face() -> None:
    for region in SPREAD:
        for direction in Direction:
            step = direction.step
            outside = Cell(
                region.max.x + step[0] if step[0] > 0 else region.min.x + step[0],
                region.max.y + step[1] if step[1] > 0 else region.min.y + step[1],
                region.max.z + step[2] if step[2] > 0 else region.min.z + step[2],
            )
            assert outside not in region


def test_a_face_is_one_cell_thick_and_inside_the_region() -> None:
    for region in SPREAD:
        for direction in Direction:
            face = region.face(direction)
            index = _axis_of(direction)

            assert face.size[index] == 1
            assert all(cell in region for cell in face.cells())


def test_a_face_of_a_region_already_one_cell_thick_is_the_region() -> None:
    assert FLAT_Y.face(Direction.UP) == FLAT_Y
    assert FLAT_Y.face(Direction.DOWN) == FLAT_Y
    assert FLAT_X.face(Direction.EAST) == FLAT_X
    assert FLAT_Z.face(Direction.NORTH) == FLAT_Z


def test_the_six_faces_are_the_shell_and_the_shell_plus_the_inset_is_the_box() -> None:
    for region in ROOMY:
        shell = {cell for direction in Direction for cell in region.face(direction).cells()}
        inside = set(region.inset(1).cells())

        assert shell & inside == set()
        assert shell | inside == set(region.cells())


def test_the_twelve_edges_are_each_shared_by_exactly_two_faces() -> None:
    for region in ROOMY:
        faces = {direction: set(region.face(direction).cells()) for direction in Direction}
        edges = region.edges()

        assert len(edges) == 12
        assert len({(edge.min, edge.max) for edge in edges}) == 12
        for edge in edges:
            cells = set(edge.cells())
            sharing = [direction for direction, face in faces.items() if cells <= face]
            assert len(sharing) == 2
            assert min(edge.size) == 1
            assert sorted(edge.size)[1] == 1


def test_the_four_corner_lines_are_full_height_at_the_four_x_z_corners() -> None:
    for region in ROOMY:
        lines = region.corners_at()

        assert len(lines) == 4
        assert [line.size for line in lines] == [(1, region.height, 1)] * 4
        assert [(line.min.x, line.min.z) for line in lines] == [
            (region.min.x, region.min.z),
            (region.max.x, region.min.z),
            (region.max.x, region.max.z),
            (region.min.x, region.max.z),
        ]


def test_an_inset_shrinks_every_axis_and_a_keyword_overrides_one() -> None:
    assert CUBE.inset(1) == Region.corners((1, 1, 1), (3, 3, 3))
    assert CUBE.inset(1, y=0) == Region.corners((1, 0, 1), (3, 4, 3))
    assert CUBE.inset(2, x=1, z=1) == Region.corners((1, 2, 1), (3, 2, 3))


def test_an_outset_grows_and_undoes_an_inset() -> None:
    for region in SPREAD:
        assert region.outset(3).inset(3) == region
        assert region.outset(2, y=0) == Region.corners(
            (region.min.x - 2, region.min.y, region.min.z - 2),
            (region.max.x + 2, region.max.y, region.max.z + 2),
        )


def test_an_inset_that_would_empty_the_box_names_the_size_and_the_amount() -> None:
    with pytest.raises(EmptyRegion) as caught:
        CUBE.inset(3)

    message = str(caught.value)
    assert "5" in message
    assert "3" in message

    with pytest.raises(EmptyRegion):
        FLAT_Y.inset(1)

    assert FLAT_Y.inset(1, y=0).size == (2, 1, 2)


def test_moved_shifts_the_whole_box_and_keeps_its_size() -> None:
    for region in SPREAD:
        moved = region.moved(x=3, y=-1, z=10)

        assert moved.size == region.size
        assert moved.min == Cell(region.min.x + 3, region.min.y - 1, region.min.z + 10)
        assert moved.moved(x=-3, y=1, z=-10) == region


def test_a_region_is_a_frozen_value_that_hashes_by_its_box() -> None:
    twin = Region.corners((4, 4, 4), (0, 0, 0))

    assert twin == CUBE
    assert hash(twin) == hash(CUBE)
    assert len({CUBE, twin, FLAT_X}) == 2

    with pytest.raises(AttributeError):
        CUBE.min = Cell(1, 1, 1)  # type: ignore[misc]


def test_every_method_hands_back_a_new_region_and_leaves_the_old_one_alone() -> None:
    before = (CUBE.min, CUBE.max)

    CUBE.inset(1)
    CUBE.outset(1)
    CUBE.moved(x=1)
    CUBE.face(Direction.UP)

    assert (CUBE.min, CUBE.max) == before


def test_a_direction_steps_one_cell_and_knows_its_opposite() -> None:
    assert Direction.NORTH.step == (0, 0, -1)
    assert Direction.SOUTH.step == (0, 0, 1)
    assert Direction.EAST.step == (1, 0, 0)
    assert Direction.WEST.step == (-1, 0, 0)
    assert Direction.UP.step == (0, 1, 0)
    assert Direction.DOWN.step == (0, -1, 0)

    for direction in Direction:
        assert direction.opposite.opposite is direction
        assert direction.opposite.step == tuple(-value for value in direction.step)


def test_a_direction_is_the_word_a_facing_property_takes() -> None:
    assert f"oak_stairs[facing={Direction.EAST}]" == "oak_stairs[facing=east]"
    assert HORIZONTAL == (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)
    assert Direction.UP not in HORIZONTAL


def _axis_of(direction: Direction) -> int:
    return next(index for index, value in enumerate(direction.step) if value)
