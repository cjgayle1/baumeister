"""The roof sheet: the four families of D18 over four identical boxes, for the eye.

A test can say a roof covers every column of its footprint and that every stair points at the
ridge. It cannot say whether the thing reads as a roof. This sheet is what answers that, and it
is the one artifact of the openings and roofs step that a human looks at rather than runs.

How to read it, west to east: gable, hip, shed falling south, flat. Every box is the same nine by
eleven shell six cells tall, so the only thing that changes from one subject to the next is the
roof, and the four are directly comparable. The first box also carries the openings, a door and a
window grid on its south wall, because they get no other look.

What to check. Every course steps down and outward from the ridge toward the eave; a roof that
steps up as it goes out has an inverted `facing` and the whole step is wrong. The hip's four
corners read as clean diagonals rather than notches. The gable's and the shed's end walls are
cobblestone, flush with the wall below, with the roof overhanging one cell past them.

Two things on the sheet are questions rather than answers, and both are here to be looked at.
The shed is much the tallest of the four: `pitch` is whole blocks of rise per cell of run, so the
shallowest shed this vocabulary can build is 45 degrees and rises a whole span from eave to high
edge. And the shed's high end stands open, because `ends` fills the two walls the slope runs
down, not the tall wall at the top of it; closing that is the author's, for now.

Each box's shell is written with the raw verbs. The massing primitives land on another branch in
the same week, so this fixture deliberately does not reach for them.

Every material is one block per role, so the same sheet comes out at every seed, as
`fixtures/coverage.py` does. The ridge trim carries its own `axis=z` because both ridge lines on
the sheet run north to south, which is the block-string orientation the building API promises
works anywhere a block name does.
"""

from baumeister.api import (
    Direction,
    MaterialSet,
    Region,
    door,
    flat_roof,
    gable_roof,
    hip_roof,
    shed_roof,
    window_grid,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

WIDTH = 9
HEIGHT = 6
LENGTH = 11
PITCH = 15
"""Cells between one subject's west wall and the next. Four clear of the widest roof, which is
the footprint plus an overhang on each side, so no two subjects touch and none is read as one."""

WALL = "cobblestone"
ROOF = MaterialSet.of("oak_stairs", secondary="oak_planks", trim="stripped_oak_log[axis=z]")
DECK = MaterialSet.of("oak_planks")
"""What a flat roof is made of. The other three are a skin of stairs, and a flat roof has no
slope for a stair to sit on, so giving it the pitched set would corrugate a deck that should
read as one surface."""

AIR = "air"

DOOR_X = 4
GRID_GAP = 3


def build(b: BuildContext) -> None:
    gable = _shell(b, 0)
    gable_roof(b, gable, ROOF, ends=WALL)
    _openings(b, gable)
    hip_roof(b, _shell(b, PITCH), ROOF)
    shed_roof(b, _shell(b, 2 * PITCH), ROOF, fall=Direction.SOUTH, ends=WALL)
    flat_roof(b, _shell(b, 3 * PITCH), DECK)


def _shell(b: BuildContext, x: int) -> Region:
    """A hollow cobblestone box with a floor and a ceiling, in the raw verbs, and its region."""
    walls = Region.sized((x, 0, 0), width=WIDTH, height=HEIGHT, length=LENGTH)
    inside = walls.inset(1)
    b.fill(walls.min.x, walls.min.y, walls.min.z, walls.max.x, walls.max.y, walls.max.z, WALL)
    b.fill(inside.min.x, inside.min.y, inside.min.z, inside.max.x, inside.max.y, inside.max.z, AIR)
    return walls


def _openings(b: BuildContext, walls: Region) -> None:
    """A door and a window grid in the south wall, which is the face the elevation reads."""
    face = Region.corners(
        (walls.min.x, walls.min.y + 1, walls.max.z), (walls.max.x, walls.max.y - 1, walls.max.z)
    )
    window_grid(b, face, gap=GRID_GAP)
    door(b, (walls.min.x + DOOR_X, walls.min.y + 1, walls.max.z), Direction.SOUTH)
