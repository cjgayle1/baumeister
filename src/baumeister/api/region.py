"""Where a primitive builds: an axis-aligned box, and the six directions that name its faces.

A `Region` is the value every primitive takes and returns (D8), so a helper an author writes
inside a blueprint speaks the same language as a shipped primitive and chains with it. It holds
the blueprint's own world coordinates, never build space: build space is a derived frame owned
by `views/`, and a region never converts.

Both corners are inclusive, matching `grid.Bounds`, so `region.width` is a block count and never
an off-by-one argument (DP1). A region is built either way an author thinks: `Region.corners`
takes two opposite corners in any order and normalizes them, the way `Grid.fill` already does,
and `Region.sized` takes an origin and a footprint.

A region is never empty (DP2). An inclusive box cannot represent nothing, and the alternatives,
an optional return or an empty flag, would put a `None` check or a truthiness check in every
primitive and every author helper. An inset that would leave nothing raises `EmptyRegion` naming
the size and the amount, and a primitive that wants "the interior if there is one" asks about the
size first.

`Direction` is this layer's own, not `views.Side` (DP3). Its values are the full words a `facing=`
property takes, so a roof primitive writes `f"oak_stairs[facing={direction}]"` and cannot get the
spelling wrong. `views.Side` is the view grammar's alphabet, four single letters with no up or
down, and it stays where it is.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from baumeister.api.errors import BadRegion, EmptyRegion
from baumeister.grid import Bounds, Cell

AXES: Final = ("x", "y", "z")


class Direction(StrEnum):
    """A face of a region, and a value a `facing=` property takes. North is -z, up is +y."""

    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"
    UP = "up"
    DOWN = "down"

    @property
    def step(self) -> tuple[int, int, int]:
        """One cell that way, as an (x, y, z) offset."""
        return _STEPS[self]

    @property
    def opposite(self) -> Direction:
        """The other end of the same axis."""
        return _OPPOSITES[self]


_STEPS: Final[dict[Direction, tuple[int, int, int]]] = {
    Direction.NORTH: (0, 0, -1),
    Direction.SOUTH: (0, 0, 1),
    Direction.EAST: (1, 0, 0),
    Direction.WEST: (-1, 0, 0),
    Direction.UP: (0, 1, 0),
    Direction.DOWN: (0, -1, 0),
}

_OPPOSITES: Final[dict[Direction, Direction]] = {
    Direction.NORTH: Direction.SOUTH,
    Direction.SOUTH: Direction.NORTH,
    Direction.EAST: Direction.WEST,
    Direction.WEST: Direction.EAST,
    Direction.UP: Direction.DOWN,
    Direction.DOWN: Direction.UP,
}

HORIZONTAL: Final = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)
"""The four walls, clockwise from north, which is the order a wall primitive walks them in."""

EDGE_PAIRS: Final = (
    (Direction.DOWN, Direction.NORTH),
    (Direction.DOWN, Direction.EAST),
    (Direction.DOWN, Direction.SOUTH),
    (Direction.DOWN, Direction.WEST),
    (Direction.UP, Direction.NORTH),
    (Direction.UP, Direction.EAST),
    (Direction.UP, Direction.SOUTH),
    (Direction.UP, Direction.WEST),
    (Direction.NORTH, Direction.WEST),
    (Direction.NORTH, Direction.EAST),
    (Direction.SOUTH, Direction.EAST),
    (Direction.SOUTH, Direction.WEST),
)
"""The twelve places two faces meet: the four at the bottom, the four at the top, then the four
uprights clockwise from north-west. Fixed, because a frame primitive draws them in this order."""

CORNER_PAIRS: Final = (
    (Direction.WEST, Direction.NORTH),
    (Direction.EAST, Direction.NORTH),
    (Direction.EAST, Direction.SOUTH),
    (Direction.WEST, Direction.SOUTH),
)
"""The four uprights, clockwise from north-west, which is where a corner pillar goes."""


@dataclass(frozen=True)
class Region:
    """An axis-aligned box in your own coordinates, inclusive at both corners.

    The value every primitive takes and returns, so calls chain and a helper you write speaks the
    same language as a shipped one. `region.min` and `region.max` are the two corner cells, both
    inside the box, so a region from y 1 to y 4 is four courses tall. Build one with
    `Region.corners` or `Region.sized` rather than by hand.
    """

    min: Cell
    max: Cell

    def __post_init__(self) -> None:
        object.__setattr__(self, "min", Cell(*self.min))
        object.__setattr__(self, "max", Cell(*self.max))
        for axis, low, high in zip(AXES, self.min, self.max, strict=True):
            if high < low:
                raise BadRegion(
                    f"a region runs from its minimum corner to its maximum one, and this one has "
                    f"{axis} from {low} to {high}; use Region.corners, which takes them in any "
                    f"order"
                )

    @classmethod
    def corners(cls, first: tuple[int, int, int], second: tuple[int, int, int]) -> Region:
        """The inclusive box between two opposite corners, given in any order."""
        low = Cell(*(min(pair) for pair in zip(first, second, strict=True)))
        high = Cell(*(max(pair) for pair in zip(first, second, strict=True)))
        return cls(min=low, max=high)

    @classmethod
    def sized(cls, origin: tuple[int, int, int], *, width: int, height: int, length: int) -> Region:
        """The box whose minimum corner is `origin`, counted in blocks on each axis."""
        for name, value in (("width", width), ("height", height), ("length", length)):
            if value < 1:
                raise BadRegion(
                    f"a region is at least one block on every axis, and {name} is {value}; "
                    f"sizes are block counts, so the smallest region is 1 by 1 by 1"
                )
        return cls(
            min=Cell(*origin),
            max=Cell(origin[0] + width - 1, origin[1] + height - 1, origin[2] + length - 1),
        )

    @classmethod
    def of(cls, bounds: Bounds) -> Region:
        """A grid's measured bounds as an authored region: the one seam between the two boxes."""
        return cls(min=bounds.min, max=bounds.max)

    @property
    def size(self) -> tuple[int, int, int]:
        """Width (x), height (y), length (z), each a block count."""
        return (
            self.max.x - self.min.x + 1,
            self.max.y - self.min.y + 1,
            self.max.z - self.min.z + 1,
        )

    @property
    def width(self) -> int:
        """Blocks across, on x."""
        return self.size[0]

    @property
    def height(self) -> int:
        """Blocks up, on y."""
        return self.size[1]

    @property
    def length(self) -> int:
        """Blocks deep, on z."""
        return self.size[2]

    @property
    def volume(self) -> int:
        """How many cells the box holds, whether or not anything is written in them."""
        width, height, length = self.size
        return width * height * length

    def cells(self) -> Iterator[Cell]:
        """Every cell in the box, ascending y then z then x, so a primitive writes bottom-up."""
        for y in range(self.min.y, self.max.y + 1):
            for z in range(self.min.z, self.max.z + 1):
                for x in range(self.min.x, self.max.x + 1):
                    yield Cell(x, y, z)

    def __contains__(self, cell: tuple[int, int, int]) -> bool:
        x, y, z = cell
        return (
            self.min.x <= x <= self.max.x
            and self.min.y <= y <= self.max.y
            and self.min.z <= z <= self.max.z
        )

    def face(self, direction: Direction) -> Region:
        """The one-cell-thick slab on that side: `face(Direction.UP)` is the ceiling course.

        A region already one cell thick on that axis is its own face.
        """
        low, high = _pinched(self.min, self.max, direction)
        return Region(min=low, max=high)

    def edges(self) -> tuple[Region, ...]:
        """The twelve one-cell-thick lines where two faces meet: four low, four high, four up.

        In order: the four at the bottom, the four at the top, then the four uprights clockwise
        from north-west.
        """
        return tuple(self._line(first, second) for first, second in EDGE_PAIRS)

    def corners_at(self) -> tuple[Region, ...]:
        """The four full-height uprights, clockwise from north-west, where a pillar goes."""
        return tuple(self._line(first, second) for first, second in CORNER_PAIRS)

    def inset(
        self, amount: int = 1, *, x: int | None = None, y: int | None = None, z: int | None = None
    ) -> Region:
        """Shrink by `amount` on every axis; a keyword overrides it for that one.

        `inset(1, y=0)` is the horizontal interior at full height. Raises `EmptyRegion` when it
        would leave nothing.
        """
        return self._shrunk(_per_axis(amount, x, y, z))

    def outset(
        self, amount: int = 1, *, x: int | None = None, y: int | None = None, z: int | None = None
    ) -> Region:
        """Grow by `amount` on every axis; `outset(1, y=0)` is a roof overhang.

        The same arithmetic as `inset` with the sign flipped, so `outset(n).inset(n)` is identity.
        """
        return self._shrunk(tuple(-value for value in _per_axis(amount, x, y, z)))

    def moved(self, x: int = 0, y: int = 0, z: int = 0) -> Region:
        """The same box somewhere else."""
        return Region(
            min=Cell(self.min.x + x, self.min.y + y, self.min.z + z),
            max=Cell(self.max.x + x, self.max.y + y, self.max.z + z),
        )

    def _line(self, first: Direction, second: Direction) -> Region:
        low, high = _pinched(self.min, self.max, first)
        low, high = _pinched(low, high, second)
        return Region(min=low, max=high)

    def _shrunk(self, amounts: tuple[int, ...]) -> Region:
        low = Cell(*(value + amount for value, amount in zip(self.min, amounts, strict=True)))
        high = Cell(*(value - amount for value, amount in zip(self.max, amounts, strict=True)))
        for axis, start, end in zip(AXES, low, high, strict=True):
            if end < start:
                raise EmptyRegion(
                    f"insetting {self.size} by {amounts} leaves nothing on {axis}, and a region "
                    f"is never empty; ask about the size before insetting a box this thin"
                )
        return Region(min=low, max=high)


def _per_axis(amount: int, x: int | None, y: int | None, z: int | None) -> tuple[int, ...]:
    return tuple(amount if value is None else value for value in (x, y, z))


def _pinched(low: Cell, high: Cell, direction: Direction) -> tuple[Cell, Cell]:
    index = next(axis for axis, value in enumerate(direction.step) if value)
    value = high[index] if direction.step[index] > 0 else low[index]
    pinched_low = list(low)
    pinched_high = list(high)
    pinched_low[index] = value
    pinched_high[index] = value
    return Cell(*pinched_low), Cell(*pinched_high)
