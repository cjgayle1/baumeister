"""What is inside a build: its rooms, and the storeys they stand on.

Everything here sits on the grid, the registry and the palette tiers, and on nothing in `views`,
`query` or `render`. That one-way dependency is what lets `views/levels.py` answer from rooms
without a cycle, and it is why the package takes no `BuildSpace`: it measures the frame from
`grid.bounds()` itself and reports build space by subtraction, exactly as `views/floors.py`
reports `(column, row)`.

There is no `errors.py`, because the package raises nothing. An empty grid and a build with no
interior are answers and not errors, which is what lets `detect_levels` keep raising `EmptyBuild`
from its fallback exactly as it does today.

This is the import surface. Nothing outside the package reaches into its modules.
"""

from baumeister.rooms.derive import MAJORITY, ROOM_MIN_CELLS, derive_rooms
from baumeister.rooms.report import Room, RoomReport, Storey

__all__ = [
    "MAJORITY",
    "ROOM_MIN_CELLS",
    "Room",
    "RoomReport",
    "Storey",
    "derive_rooms",
]
