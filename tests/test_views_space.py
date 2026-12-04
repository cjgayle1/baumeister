"""Build space is world space shifted to the bounds' minimum corner, and nothing else.

Every grid here has a negative minimum corner on purpose. Build and world coordinates agree
whenever the minimum corner is the origin, so a test on a grid at the origin would pass with the
conversion left out entirely.
"""

import pytest

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import Axis, BuildSpace, EmptyBuild, Side, label

STONE = BlockState("stone")


def offset_grid() -> Grid:
    grid = Grid()
    grid.fill(-4, -1, -7, 2, 3, 1, STONE)
    return grid


def test_a_world_coordinate_round_trips_through_build_space() -> None:
    space = BuildSpace.of(offset_grid())

    for axis, world in ((Axis.X, -4), (Axis.X, 2), (Axis.Y, -1), (Axis.Z, -7), (Axis.Z, 0)):
        assert space.world(axis, space.build(axis, world)) == world


def test_build_space_puts_zero_on_the_minimum_corner() -> None:
    space = BuildSpace.of(offset_grid())

    assert space.build(Axis.X, -4) == 0
    assert space.build(Axis.Y, -1) == 0
    assert space.build(Axis.Z, -7) == 0
    assert space.world(Axis.X, 0) == -4
    assert space.world(Axis.Z, 3) == -4


def test_extent_is_the_bounds_size_on_that_axis() -> None:
    grid = offset_grid()
    space = BuildSpace.of(grid)
    bounds = grid.bounds()
    assert bounds is not None

    width, height, length = bounds.size

    assert space.extent(Axis.X) == width
    assert space.extent(Axis.Y) == height
    assert space.extent(Axis.Z) == length


def test_a_view_name_pads_to_two_digits_and_widens_past_them() -> None:
    assert label(0) == "00"
    assert label(9) == "09"
    assert label(10) == "10"
    assert label(100) == "100"


def test_a_side_names_its_axis_and_its_direction() -> None:
    assert Side.NORTH.axis == Axis.Z
    assert Side.SOUTH.axis == Axis.Z
    assert Side.EAST.axis == Axis.X
    assert Side.WEST.axis == Axis.X

    assert Side.NORTH.toward_origin
    assert Side.WEST.toward_origin
    assert not Side.SOUTH.toward_origin
    assert not Side.EAST.toward_origin


def test_a_frame_over_nothing_is_refused() -> None:
    with pytest.raises(EmptyBuild):
        BuildSpace.of(Grid())
