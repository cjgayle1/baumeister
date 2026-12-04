"""Structures the round trip and the paste lane share.

Each builder returns a fresh grid, so a test that mutates one never disturbs another.
"""

from collections.abc import Callable, Mapping
from typing import Final

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.registry import default_registry

STONE = BlockState("stone")

FAMILIES = ("oak_stairs", "cobblestone_wall", "oak_door", "glass_pane", "oak_fence")
WIDE_PALETTE = 200


def one_block() -> Grid:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    return grid


def negative_everywhere() -> Grid:
    grid = Grid()
    grid.set_block(-7, -3, -11, STONE)
    return grid


def solid_cube() -> Grid:
    grid = Grid()
    grid.fill(10, 64, -5, 12, 66, -3, STONE)
    return grid


def hollow_box() -> Grid:
    grid = Grid()
    grid.fill(0, 0, 0, 4, 4, 4, STONE)
    grid.fill(1, 1, 1, 3, 3, 3, BlockState("air"))
    return grid


def cleared_cells() -> Grid:
    """The sparse case: identical in the file, different in the grid's history."""
    grid = solid_cube()
    grid.set_block(11, 65, -4, BlockState("air"))
    grid.set_block(10, 64, -5, BlockState("air"))
    return grid


def every_shape_family() -> Grid:
    """The long state strings the finalizer will produce in step 7."""
    registry = default_registry()
    grid = Grid()
    for index, name in enumerate(FAMILIES):
        grid.set_block(index, 0, 0, registry.state(name))
    return grid


def more_states_than_one_varint_byte() -> Grid:
    """The fixture that would catch a single-byte block array."""
    registry = default_registry()
    names = [
        name for name in sorted(registry.names()) if registry.default(name).name != "minecraft:air"
    ]
    grid = Grid()
    for index, name in enumerate(names[:WIDE_PALETTE]):
        grid.set_block(index, 0, 0, registry.default(name))
    return grid


def flat_column() -> Grid:
    grid = Grid()
    grid.fill(3, 0, 3, 3, 8, 3, STONE)
    return grid


def flat_row() -> Grid:
    grid = Grid()
    grid.fill(0, 0, 0, 0, 0, 8, STONE)
    return grid


FENCE: Final = "oak_fence"


def fence_pair() -> Grid:
    """Two oak fences side by side along x, as a blueprint writes them: completed by the registry,
    so every side is explicitly false until the finalizer says otherwise."""
    registry = default_registry()
    grid = Grid()
    grid.set_block(0, 0, 0, registry.state(FENCE))
    grid.set_block(1, 0, 0, registry.state(FENCE))
    return grid


def fence_pair_claiming_a_side() -> Grid:
    """The same pair, but the blueprint wrote `north=true` on the west fence with nothing to its
    north. D7 says the finalizer overrides it, so its finalized form is `fence_pair_finalized`."""
    registry = default_registry()
    grid = Grid()
    grid.set_block(0, 0, 0, registry.state(f"{FENCE}[north=true]"))
    grid.set_block(1, 0, 0, registry.state(FENCE))
    return grid


def fence_pair_finalized() -> Grid:
    """What the finalizer must produce for either pair: `east=true` on the west fence, `west=true`
    on the east fence, every other side false. Written by hand with `Grid.set_finalized`, so it is
    the expectation the fast suite compares `finalize` against."""
    grid = fence_pair()
    grid.set_finalized(0, 0, 0, grid.get_block(0, 0, 0).with_properties(east="true"))
    grid.set_finalized(1, 0, 0, grid.get_block(1, 0, 0).with_properties(west="true"))
    return grid


def built(cells: Mapping[tuple[int, int, int], str]) -> Grid:
    """A grid with each cell written, in the mapping's order, as the registry completes it."""
    registry = default_registry()
    grid = Grid()
    for (x, y, z), text in cells.items():
        grid.set_block(x, y, z, registry.state(text))
    return grid


def fences() -> Grid:
    """Every branch of a fence's connection on one layer, cases apart by at least one air cell:
    runs, corners, a T, a cross, a lone post; wooden against nether brick; gates across and along;
    sturdy faces (stone, glass, shroomlight, a stair's back) against exceptions (leaves, a carved
    pumpkin, a barrier) and a slab's side; and a fence claiming sides it does not have."""
    return built(
        {
            (0, 0, 0): FENCE,
            (1, 0, 0): FENCE,
            (2, 0, 0): FENCE,
            (4, 0, 0): FENCE,
            (5, 0, 0): FENCE,
            (4, 0, 1): FENCE,
            (7, 0, 0): FENCE,
            (8, 0, 0): FENCE,
            (9, 0, 0): FENCE,
            (8, 0, 1): FENCE,
            (12, 0, 0): FENCE,
            (11, 0, 1): FENCE,
            (12, 0, 1): FENCE,
            (13, 0, 1): FENCE,
            (12, 0, 2): FENCE,
            (15, 0, 0): FENCE,
            (0, 0, 4): FENCE,
            (1, 0, 4): "spruce_fence",
            (3, 0, 4): FENCE,
            (4, 0, 4): "nether_brick_fence",
            (6, 0, 4): "nether_brick_fence",
            (7, 0, 4): "nether_brick_fence",
            (9, 0, 4): "oak_fence_gate[facing=north]",
            (10, 0, 4): FENCE,
            (11, 0, 4): "oak_fence_gate[facing=east]",
            (0, 0, 7): "stone",
            (1, 0, 7): FENCE,
            (2, 0, 7): "glass",
            (1, 0, 6): "shroomlight",
            (4, 0, 7): "oak_leaves[persistent=true]",
            (5, 0, 7): FENCE,
            (6, 0, 7): "carved_pumpkin",
            (5, 0, 6): "barrier",
            (8, 0, 7): "oak_slab",
            (9, 0, 7): FENCE,
            (10, 0, 7): "oak_stairs[facing=west]",
            (13, 0, 7): f"{FENCE}[north=true,south=true]",
        }
    )


WALL: Final = "cobblestone_wall"


def _run(z: int, y: int = 0, length: int = 3) -> dict[tuple[int, int, int], str]:
    return {(x, y, z): WALL for x in range(length)}


def walls() -> Grid:
    """Every branch of a wall's sides and post, cases a row of air apart along z: a straight run,
    the same run under stone, a bottom slab and a torch; a lone wall, a pair of ends, an L, a T and
    a cross; a lone wall stacked on a run; connections to stone, a pane and a gate across (the
    pane and gate written as the game leaves them, since their own states are not the wall's),
    none to a fence or leaves; and a wall claiming a tall side and no post."""
    cells: dict[tuple[int, int, int], str] = {}
    cells.update(_run(0))
    cells.update(_run(2))
    cells[(1, 1, 2)] = "stone"
    cells.update(_run(4))
    cells[(1, 1, 4)] = "stone_slab[type=bottom]"
    cells.update(_run(6))
    cells[(1, 1, 6)] = "torch"
    cells[(0, 0, 8)] = WALL
    cells.update(_run(10, length=2))
    cells.update({(0, 0, 12): WALL, (1, 0, 12): WALL, (0, 0, 13): WALL})
    cells.update(_run(15))
    cells[(1, 0, 16)] = WALL
    cells.update(_run(19))
    cells.update({(1, 0, 18): WALL, (1, 0, 20): WALL})
    cells.update(_run(22))
    cells[(1, 1, 22)] = WALL
    cells.update({(0, 0, 24): "stone", (1, 0, 24): WALL, (2, 0, 24): "glass_pane[west=true]"})
    cells.update({(0, 0, 26): WALL, (1, 0, 26): "oak_fence_gate[facing=north,in_wall=true]"})
    cells.update(
        {(0, 0, 28): "oak_fence", (1, 0, 28): WALL, (2, 0, 28): "oak_leaves[persistent=true]"}
    )
    cells[(0, 0, 30)] = f"{WALL}[north=tall,up=false]"
    return built(cells)


PANE: Final = "glass_pane"


def panes() -> Grid:
    """Every branch of a pane's connection on one layer, cases apart by at least one air cell:
    runs, an L, a T, a cross, a lone pane; bars of iron and copper against panes; a wall and stone
    (connect) against leaves, a fence and a gate (do not); and a pane claiming a side. The copper
    bars are waxed so they cannot weather while the lane runs."""
    return built(
        {
            (0, 0, 0): PANE,
            (1, 0, 0): PANE,
            (2, 0, 0): PANE,
            (4, 0, 0): PANE,
            (5, 0, 0): PANE,
            (4, 0, 1): PANE,
            (7, 0, 0): PANE,
            (8, 0, 0): PANE,
            (9, 0, 0): PANE,
            (8, 0, 1): PANE,
            (12, 0, 0): PANE,
            (11, 0, 1): PANE,
            (12, 0, 1): PANE,
            (13, 0, 1): PANE,
            (12, 0, 2): PANE,
            (15, 0, 0): PANE,
            (0, 0, 4): "iron_bars",
            (1, 0, 4): PANE,
            (3, 0, 4): "red_stained_glass_pane",
            (4, 0, 4): "waxed_copper_bars",
            (6, 0, 4): PANE,
            (7, 0, 4): WALL,
            (9, 0, 4): PANE,
            (10, 0, 4): "stone",
            (0, 0, 7): "oak_leaves[persistent=true]",
            (1, 0, 7): PANE,
            (2, 0, 7): FENCE,
            (1, 0, 6): "oak_fence_gate[facing=east]",
            (5, 0, 7): f"{PANE}[east=true]",
        }
    )


STAIRS: Final = "oak_stairs"


def _stairs_at_half(half: str, x: int) -> dict[tuple[int, int, int], str]:
    def stair(facing: str, name: str = STAIRS) -> str:
        return f"{name}[facing={facing},half={half}]"

    other = "top" if half == "bottom" else "bottom"
    return {
        (x, 0, 0): stair("north"),
        (x + 1, 0, 0): stair("north"),
        (x + 1, 0, 2): stair("west"),
        (x + 1, 0, 3): stair("north"),
        (x + 4, 0, 2): stair("east"),
        (x + 4, 0, 3): stair("north"),
        (x + 7, 0, 2): stair("north"),
        (x + 7, 0, 3): stair("west", name="stone_brick_stairs"),
        (x + 10, 0, 2): stair("north"),
        (x + 10, 0, 3): stair("east"),
        (x + 13, 0, 2): f"{STAIRS}[facing=west,half={other}]",
        (x + 13, 0, 3): stair("north"),
        (x + 16, 0, 2): stair("west"),
        (x + 16, 0, 3): stair("north"),
        (x + 17, 0, 3): stair("north"),
        (x + 19, 0, 2): stair("north"),
        (x + 20, 0, 2): stair("east"),
        (x + 20, 0, 3): stair("south"),
        (x + 19, 0, 3): stair("west"),
        (x + 23, 0, 2): f"{STAIRS}[facing=north,half={half},shape=inner_left]",
    }


def stairs() -> Grid:
    """Every stair shape at both halves, bottom cases on the left and top cases on the right,
    apart by at least one air cell: a straight pair; outer left and right; inner left and right
    (one corner turned by a stone brick stair); a would-be corner whose neighbour is the other
    half; a would-be corner blocked by a same-facing stair; a ring of four whose corners all
    turn; and a lone stair claiming a corner."""
    cells = _stairs_at_half("bottom", 0)
    cells.update(_stairs_at_half("top", 26))
    return built(cells)


DOOR: Final = "oak_door"


def _door(
    cells: dict[tuple[int, int, int], str],
    x: int,
    z: int,
    lower: str,
    upper: str | None = None,
    name: str = DOOR,
) -> None:
    cells[(x, 0, z)] = f"{name}[half=lower,{lower}]"
    cells[(x, 1, z)] = f"{name}[half=upper,{upper or lower}]"


def doors() -> Grid:
    """Every hinge case on the bottom layer, both halves always written, cases apart by at least
    one air cell: lone doors keeping left and right; stone on the left at both heights (left)
    and on the right (right), and one stone on the right, lower only (right); double doors facing
    east and north written with both hinges wrong; an open door facing south; an upper half written
    with the wrong facing and hinge; and an iron door. Left is `counter_clockwise` of facing."""
    cells: dict[tuple[int, int, int], str] = {}
    _door(cells, 0, 0, "facing=north,hinge=left")
    _door(cells, 3, 0, "facing=north,hinge=right")
    _door(cells, 7, 0, "facing=north,hinge=right")
    cells.update({(6, 0, 0): "stone", (6, 1, 0): "stone"})
    _door(cells, 10, 0, "facing=north,hinge=left")
    cells.update({(11, 0, 0): "stone", (11, 1, 0): "stone"})
    _door(cells, 14, 0, "facing=north,hinge=left")
    cells[(15, 0, 0)] = "stone"
    _door(cells, 0, 4, "facing=east,hinge=right")
    _door(cells, 0, 5, "facing=east,hinge=left")
    _door(cells, 3, 4, "facing=north,hinge=right")
    _door(cells, 4, 4, "facing=north,hinge=left")
    _door(cells, 7, 4, "facing=south,hinge=left,open=true")
    _door(cells, 10, 4, "facing=north,hinge=left", upper="facing=west,hinge=right")
    _door(cells, 13, 4, "facing=west,hinge=left", name="iron_door")
    return built(cells)


FIXTURES: dict[str, Callable[[], Grid]] = {
    "one block": one_block,
    "negative on every axis": negative_everywhere,
    "a solid cube": solid_cube,
    "a hollow box": hollow_box,
    "cells cleared after the fact": cleared_cells,
    "one of every shape family": every_shape_family,
    "a palette past one varint byte": more_states_than_one_varint_byte,
    "a flat column": flat_column,
    "a flat row": flat_row,
    "a fence pair": fence_pair,
    "fences": fences,
    "walls": walls,
    "panes": panes,
    "stairs": stairs,
    "doors": doors,
}
