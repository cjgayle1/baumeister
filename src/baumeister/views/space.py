"""Coordinates as a view name carries them, and the sides a view can be taken from.

A view name is written in build space (D8): zero at the bounds' minimum corner. That is already
the frame `relative_cells` keys a schematic on (`schematic/writer.py`), so a view name and a
schematic index agree and this package invents no second frame.

The grid holds world coordinates and clipping never re-origins, because world coordinates are the
only ones that survive a clip unchanged. So `BuildSpace` converts at the edge, once, where a name
is parsed, and everything below it works in the frame the grid already speaks.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from baumeister.grid import Bounds, Grid
from baumeister.views.errors import EmptyBuild

PAD: Final = 2


class Axis(StrEnum):
    X = "x"
    Y = "y"
    Z = "z"


class Side(StrEnum):
    """A horizontal face of the build, as a view name spells it."""

    NORTH = "n"
    SOUTH = "s"
    EAST = "e"
    WEST = "w"

    @property
    def axis(self) -> Axis:
        """z for north and south, x for east and west."""
        return Axis.Z if self in (Side.NORTH, Side.SOUTH) else Axis.X

    @property
    def toward_origin(self) -> bool:
        """True for north and west, the two sides that face the bounds' minimum corner."""
        return self in (Side.NORTH, Side.WEST)


@dataclass(frozen=True)
class BuildSpace:
    """Coordinates as a view name carries them: zero at the bounds' minimum corner (D8)."""

    bounds: Bounds

    @classmethod
    def of(cls, grid: Grid) -> BuildSpace:
        """The frame of a grid's placed cells. Raises EmptyBuild when nothing is placed."""
        bounds = grid.bounds()
        if bounds is None:
            raise EmptyBuild(
                "nothing is placed, so the build has no minimum corner to measure a view name "
                "from; build something before asking for a view"
            )
        return cls(bounds=bounds)

    def world(self, axis: Axis, coordinate: int) -> int:
        """The build coordinate `coordinate` as the grid holds it."""
        return _minimum(self.bounds, axis) + coordinate

    def build(self, axis: Axis, coordinate: int) -> int:
        """The world coordinate `coordinate` as a view name writes it."""
        return coordinate - _minimum(self.bounds, axis)

    def extent(self, axis: Axis) -> int:
        """How many cells the build spans on an axis, inclusive."""
        width, height, length = self.bounds.size
        return {Axis.X: width, Axis.Y: height, Axis.Z: length}[axis]


def label(coordinate: int) -> str:
    """A coordinate as a view name spells it.

    Zero-padded to PAD digits and wider when it must be: D8's "zero-padded to two digits" is a
    minimum, not a width, because truncating a coordinate of 100 would make two views share a
    name.
    """
    return f"{coordinate:0{PAD}d}"


def _minimum(bounds: Bounds, axis: Axis) -> int:
    return {Axis.X: bounds.min.x, Axis.Y: bounds.min.y, Axis.Z: bounds.min.z}[axis]
