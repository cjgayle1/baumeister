"""What a room is, once it has been derived, and how the storeys gather them.

Every coordinate here is build space: zero at the build's minimum corner, the same numbers a
view name carries and `query` prints. Nothing in this module measures anything; it is the shape
`derive.py` fills in, so a reader can see what a room is said to be before reading how it is
found.
"""

from __future__ import annotations

from dataclasses import dataclass

from baumeister.grid import Cell


@dataclass(frozen=True)
class Room:
    """One enclosed volume of a build, derived and never declared (D5)."""

    floor_y: int
    """The course the room stands on."""

    plan_y: int
    """floor_y + 1: the course the footprint was read at, where the walls and doors are."""

    ceiling_y: int
    """The commonest first placed course above the footprint, the lowest when two tie.

    Commonest and not lowest, because under a gable every row has a different ceiling and the
    room's height is the one most of it has.
    """

    footprint: frozenset[tuple[int, int]]
    """(column, row) of every air cell of the room's own course. The numbers
    `Projection.columns` and `Floor.openings` carry."""

    doors: frozenset[Cell]
    """The lower half of every door on the room's boundary. A door between two rooms is in
    both, because it is."""

    lights: frozenset[Cell]
    """Every light-emitting block inside the room or on its walls and ceiling."""

    @property
    def cells(self) -> int:
        return len(self.footprint)

    @property
    def height(self) -> int:
        """ceiling_y - plan_y: the clear courses a person stands in."""
        return self.ceiling_y - self.plan_y


@dataclass(frozen=True)
class Storey:
    """One floor of a build and the rooms that stand on it (D17)."""

    floor_y: int
    plan_y: int
    cut_y: int
    """The course a dollhouse cutaway of this storey is taken at: the commonest ceiling of its
    rooms, weighted by footprint."""

    rooms: tuple[Room, ...]

    @property
    def standing(self) -> int:
        """The footprint of every room on this storey."""
        return sum(room.cells for room in self.rooms)


@dataclass(frozen=True)
class RoomReport:
    """What a build's interior is, or that it has none."""

    storeys: tuple[Storey, ...]

    @property
    def rooms(self) -> tuple[Room, ...]:
        """Every room, bottom storey first, numbered the way `query stats` numbers them."""
        return tuple(room for storey in self.storeys for room in storey.rooms)
