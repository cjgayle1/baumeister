"""The four horizontal sides, with the turns vanilla's rules take (`Direction` in the jar)."""

from enum import StrEnum


class Side(StrEnum):
    NORTH = "north"
    EAST = "east"
    SOUTH = "south"
    WEST = "west"

    @property
    def dx(self) -> int:
        return _STEPS[self][0]

    @property
    def dz(self) -> int:
        return _STEPS[self][1]

    @property
    def opposite(self) -> "Side":
        return _ORDER[(_ORDER.index(self) + 2) % 4]

    @property
    def clockwise(self) -> "Side":
        return _ORDER[(_ORDER.index(self) + 1) % 4]

    @property
    def counter_clockwise(self) -> "Side":
        return _ORDER[(_ORDER.index(self) + 3) % 4]

    @property
    def axis(self) -> str:
        return "z" if self in (Side.NORTH, Side.SOUTH) else "x"


_ORDER = (Side.NORTH, Side.EAST, Side.SOUTH, Side.WEST)
_STEPS = {Side.NORTH: (0, -1), Side.EAST: (1, 0), Side.SOUTH: (0, 1), Side.WEST: (-1, 0)}
