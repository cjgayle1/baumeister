"""The P1 paste gate (step 11): every family the finalizer owns, in every state it computes.

One small layout on the ground: fence cases (a corner, a T, a lone post, a run through a gate), a
wall run with a stone on its middle post, a pane and an iron bars row against walls and stone, the
five stair shapes at both halves, and a double door with both hinges. Zones sit at least one air
cell apart so none connects to another. Every state is written bare; the finalizer completes it.
"""

from baumeister.blueprint import BuildContext

API_VERSION = 1

FENCE = "oak_fence"
GATE = "oak_fence_gate[facing=north]"
WALL = "cobblestone_wall"
PANE = "glass_pane"
BARS = "iron_bars"
STONE = "stone"
STAIRS = "oak_stairs"
DOOR = "oak_door"

WALL_Z = 4
ROW_Z = 7
BOTTOM_STAIRS_Z = 10
TOP_STAIRS_Z = 13
DOOR_Z = 17


def build(b: BuildContext) -> None:
    _fences(b)
    _walls(b)
    _panes_and_bars(b)
    _stairs(b, BOTTOM_STAIRS_Z, "bottom")
    _stairs(b, TOP_STAIRS_Z, "top")
    _double_door(b)


def _fences(b: BuildContext) -> None:
    for x, z in ((0, 0), (1, 0), (0, 1)):
        b.set_block(x, 0, z, FENCE)
    for x, z in ((3, 0), (4, 0), (5, 0), (4, 1)):
        b.set_block(x, 0, z, FENCE)
    b.set_block(7, 0, 0, FENCE)
    b.set_block(9, 0, 0, FENCE)
    b.set_block(10, 0, 0, GATE)
    b.set_block(11, 0, 0, FENCE)


def _walls(b: BuildContext) -> None:
    b.fill(0, 0, WALL_Z, 2, 0, WALL_Z, WALL)
    b.set_block(1, 1, WALL_Z, STONE)


def _panes_and_bars(b: BuildContext) -> None:
    b.set_block(0, 0, ROW_Z, WALL)
    b.fill(1, 0, ROW_Z, 2, 0, ROW_Z, PANE)
    b.set_block(3, 0, ROW_Z, STONE)
    b.set_block(5, 0, ROW_Z, STONE)
    b.set_block(6, 0, ROW_Z, BARS)
    b.set_block(7, 0, ROW_Z, WALL)


def _stairs(b: BuildContext, z: int, half: str) -> None:
    """Straight at x 0 and 1, outer_left at (3, z+1), outer_right at (6, z+1), inner_left at
    (9, z), inner_right at (12, z)."""
    for x, dz, facing in (
        (0, 0, "north"),
        (1, 0, "north"),
        (3, 0, "west"),
        (3, 1, "north"),
        (6, 0, "east"),
        (6, 1, "north"),
        (9, 0, "north"),
        (9, 1, "west"),
        (12, 0, "north"),
        (12, 1, "east"),
    ):
        b.set_block(x, 0, z + dz, f"{STAIRS}[facing={facing},half={half}]")


def _double_door(b: BuildContext) -> None:
    for x in (0, 1):
        b.set_block(x, 0, DOOR_Z, f"{DOOR}[half=lower,facing=south]")
        b.set_block(x, 1, DOOR_Z, f"{DOOR}[half=upper,facing=south]")
