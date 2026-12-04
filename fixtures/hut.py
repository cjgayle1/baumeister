"""The P2 one-room hut, unchanged as a building, written in massing primitives.

Cobblestone walls with some mossy blocks drawn from a weighted material set, an oak plank floor
and roof, a porch with a fence rail, a stepped stair roof edge, a two-block oak door and a glass
pane window. The same nine by five by ten box and the same 222 cells the raw-verb version placed,
so everything measured against this fixture still measures the same building.

What changed is the authorship. Every cell here is placed by a registered primitive, so every
placement event carries a label and the raw count is zero: this is the first reading of the
instrument D3 and the P3 gate hold a ceiling on. The door, the window and the stair skirt are
`box` and `beam` holding an authored block state, because `door`, `window` and the roof families
are step 3's; moving those five calls onto the real openings is owed once step 3 lands.
"""

from baumeister.api import Direction, MaterialSet, Region, beam, box, ceiling, floor, walls
from baumeister.blueprint import BuildContext

API_VERSION = 1

LOW = 0
HIGH = 6
PORCH = -2
TOP = 3
ROOF = TOP + 1
DOOR_X = 3
WINDOW_Z = 3
MOSS = 0.2

DECK = Region.corners((LOW, 0, PORCH), (HIGH, 0, HIGH))
ROOM = Region.corners((LOW, 1, LOW), (HIGH, TOP, HIGH))
SHELL = Region.corners((LOW, 1, LOW), (HIGH, ROOF, HIGH))

DOOR_LOWER = Region.sized((DOOR_X, 1, LOW), width=1, height=1, length=1)
DOOR_UPPER = DOOR_LOWER.moved(y=1)
WINDOW = Region.sized((LOW, 2, WINDOW_Z), width=1, height=1, length=1)

RAIL_WEST = Region.corners((LOW, 1, PORCH), (DOOR_X - 1, 1, PORCH))
RAIL_EAST = Region.corners((DOOR_X + 1, 1, PORCH), (HIGH, 1, PORCH))

FRINGE = Region.corners((LOW - 1, ROOF, LOW - 1), (HIGH + 1, ROOF, HIGH + 1))
SKIRT_NORTH = FRINGE.face(Direction.NORTH)
SKIRT_SOUTH = FRINGE.face(Direction.SOUTH)
SKIRT_WEST = FRINGE.face(Direction.WEST).inset(1, x=0, y=0)
SKIRT_EAST = FRINGE.face(Direction.EAST).inset(1, x=0, y=0)

ROUGH = MaterialSet.of([("cobblestone", 1 - MOSS), ("mossy_cobblestone", MOSS)])


def build(b: BuildContext) -> None:
    floor(b, DECK, "oak_planks")
    walls(b, ROOM, ROUGH)
    ceiling(b, SHELL, "oak_planks")
    box(b, DOOR_LOWER, "oak_door[half=lower,facing=south]")
    box(b, DOOR_UPPER, "oak_door[half=upper,facing=south]")
    box(b, WINDOW, "glass_pane")
    beam(b, RAIL_WEST, "oak_fence")
    beam(b, RAIL_EAST, "oak_fence")
    beam(b, SKIRT_NORTH, "oak_stairs[facing=south]")
    beam(b, SKIRT_SOUTH, "oak_stairs[facing=north]")
    beam(b, SKIRT_WEST, "oak_stairs[facing=east]")
    beam(b, SKIRT_EAST, "oak_stairs[facing=west]")
