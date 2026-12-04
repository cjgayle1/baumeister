"""The P2 gate house (step 9, D4), built once here and loaded by both twins.

A two-storey cottage in the P1 raw verbs: a cobblestone ground storey holding a pantry, a hall
and a kitchen; a plaster and spruce-timber upper storey holding a study and a loft; a spruce stair
between them; a 45 degree dark oak gable roof with a stone brick chimney; a porch with a fence
rail. Every room is lit and every outside wall has a window where a room wants one.

This file is not a blueprint. It defines no `build` and no `API_VERSION`, so `load_blueprint`
refuses it and it cannot be built by mistake. `fixtures/gate_p2.py` and
`fixtures/gate_p2_defects.py` are the blueprints: each loads this file by path (the `fixtures`
package is not importable from the installed console script) and calls `house(b, defects)` with
the empty set or with `DEFECTS`. The twins are therefore one construction and not two, and a cell
that differs between them is a planted defect and never drift between two hand-written houses.

The copy of a twin that `build` leaves under `iter_01/blueprint.py` is a record, not a runnable
file: it loads its sibling by `__file__`, and the copy has no sibling. Nothing in the engine
executes the copy.

Every defect is a branch inside one helper here, taken when its name is in `defects`. No branch
reads `b.rng`; the only `b.rng` use in the house is which ground-wall cells are mossy, so both
twins are the same at every seed and differ from each other by the defects alone.

The vocabulary is restricted to blocks the step 8 coverage sheet showed drawing right (D17). No
bed, sign, chest, banner, bell or decorated pot: at drop 26.2 those draw magenta, and D4 says
nothing in the clean twin may read as a defect. `ladder` is not in the tiers and never stood on
the sheet, so the stair between floors is a stair.

Coordinates are world coordinates: x east, z south, y up. Build space, which `query` prints and
view names carry, is world plus (1, 0, 1) because the roof overhangs by one on every side.
"""

from baumeister.blueprint import BuildContext

FLOATING_BLOCK = "floating_block"
HOLE_IN_UPPER_FLOOR = "hole_in_upper_floor"
STAIR_FACING_WRONG_WAY = "stair_facing_wrong_way"
SEALED_UNLIT_ROOM = "sealed_unlit_room"
FENCE_NOT_CONNECTED = "fence_not_connected"
DEFECTS: frozenset[str] = frozenset(
    (
        FLOATING_BLOCK,
        HOLE_IN_UPPER_FLOOR,
        STAIR_FACING_WRONG_WAY,
        SEALED_UNLIT_ROOM,
        FENCE_NOT_CONNECTED,
    )
)
"""The five kinds D4 names, one branch each."""

WEST, EAST = 0, 14
NORTH, SOUTH = 0, 11
GROUND, UPPER = 0, 4
GROUND_TOP, UPPER_TOP = 3, 7
EAVE = 7
RIDGE = 13
ROOF_CUT = EAVE + 2
"""The first roof course over the interior, where `detect_levels` cuts the upper storey.

Under a gable every interior row has a different ceiling. The house is twelve deep so every roof
course pairs with one row on each slope, every height ties, and `_commonest` takes the lowest:
this course. Nothing hangs from it and no upper-floor furniture stacks within two cells of it.
"""
STAIR_X = 7
DOOR_X = 7
KITCHEN_WALL_X = 9
PANTRY_WALL_X, PANTRY_WALL_Z = 4, 4
CHIMNEY_X = 11
PORCH = (3, 11, 12, 14)
"""x0, x1, z0, z1 of the porch deck, south of the front wall."""
MOSS = 0.15

FLOOR = "oak_planks"
UPPER_FLOOR = "spruce_planks"
STONE = "cobblestone"
MOSSY = "mossy_cobblestone"
PLASTER = "white_terracotta"
TIMBER = "spruce_log"
PANE = "glass_pane"
DOOR = "oak_door"
ROOF = "dark_oak_stairs"
CHIMNEY = "stone_bricks"
CHIMNEY_POT = "stone_brick_wall"
PARTITION = "oak_planks"
STAIR = "spruce_stairs"
STAIR_FILL = "spruce_planks"
FENCE = "oak_fence"
PORCH_ROOF = "spruce_slab[type=bottom]"
LANTERN = "lantern"
HANGING_LANTERN = "lantern[hanging=true]"
CHAIN = "iron_chain"
AIR = "air"


def house(b: BuildContext, defects: frozenset[str] = frozenset()) -> None:
    unknown = defects - DEFECTS
    if unknown:
        raise ValueError(f"no such defect: {', '.join(sorted(unknown))}")
    _floors(b, defects)
    _walls(b)
    _windows(b)
    _front_door(b)
    _roof(b)
    _chimney(b, defects)
    _partitions(b, defects)
    _stair(b, defects)
    _porch(b, defects)
    _pantry(b)
    _hall(b)
    _kitchen(b)
    _study(b)
    _loft(b)


def _floors(b: BuildContext, defects: frozenset[str]) -> None:
    b.fill(WEST, GROUND, NORTH, EAST, GROUND, SOUTH, FLOOR)
    b.fill(WEST, UPPER, NORTH, EAST, UPPER, SOUTH, UPPER_FLOOR)
    b.set_block(STAIR_X, UPPER, 2, AIR)
    b.set_block(STAIR_X, UPPER, 3, AIR)
    if HOLE_IN_UPPER_FLOOR in defects:
        b.set_block(5, UPPER, 2, AIR)


def _walls(b: BuildContext) -> None:
    for y in range(GROUND + 1, GROUND_TOP + 1):
        for x, z in _perimeter():
            b.set_block(x, y, z, MOSSY if b.rng.random() < MOSS else STONE)
    for y in range(UPPER + 1, UPPER_TOP + 1):
        for x, z in _perimeter():
            b.set_block(x, y, z, PLASTER)
    for x, z in ((WEST, NORTH), (EAST, NORTH), (WEST, SOUTH), (EAST, SOUTH)):
        b.fill(x, GROUND + 1, z, x, UPPER_TOP, z, TIMBER)
    for z in (NORTH, SOUTH):
        b.fill(DOOR_X, UPPER + 1, z, DOOR_X, UPPER_TOP, z, TIMBER)
    for k in range(1, 6):
        for x in (WEST, EAST):
            b.fill(x, EAVE + k, NORTH + k, x, EAVE + k, SOUTH - k, PLASTER)


def _perimeter() -> list[tuple[int, int]]:
    cells: list[tuple[int, int]] = []
    for x in range(WEST, EAST + 1):
        for z in range(NORTH, SOUTH + 1):
            if x in (WEST, EAST) or z in (NORTH, SOUTH):
                cells.append((x, z))
    return cells


def _windows(b: BuildContext) -> None:
    ground = GROUND + 2
    upper = UPPER + 2
    gable = ROOF_CUT
    for x in (3, 4, 10, 11):
        b.set_block(x, ground, SOUTH, PANE)
        b.set_block(x, upper, SOUTH, PANE)
    b.set_block(13, ground, NORTH, PANE)
    for x in (4, 5, 13):
        b.set_block(x, upper, NORTH, PANE)
    for z in (6, 7):
        b.set_block(WEST, ground, z, PANE)
    for z in (4, 5):
        b.set_block(EAST, ground, z, PANE)
    for z in (5, 6):
        for x in (WEST, EAST):
            b.set_block(x, upper, z, PANE)
            b.set_block(x, gable, z, PANE)


def _front_door(b: BuildContext) -> None:
    _door(b, DOOR_X, GROUND + 1, SOUTH, "north")


def _door(b: BuildContext, x: int, y: int, z: int, facing: str) -> None:
    b.set_block(x, y, z, f"{DOOR}[half=lower,facing={facing}]")
    b.set_block(x, y + 1, z, f"{DOOR}[half=upper,facing={facing}]")


def _roof(b: BuildContext) -> None:
    for k in range(0, 7):
        y = EAVE + k
        b.fill(WEST - 1, y, NORTH + k - 1, EAST + 1, y, NORTH + k - 1, f"{ROOF}[facing=south]")
        b.fill(WEST - 1, y, SOUTH - k + 1, EAST + 1, y, SOUTH - k + 1, f"{ROOF}[facing=north]")


def _chimney(b: BuildContext, defects: frozenset[str]) -> None:
    b.fill(CHIMNEY_X, GROUND + 1, NORTH, CHIMNEY_X, 10, NORTH, CHIMNEY)
    b.set_block(CHIMNEY_X, 11, NORTH, CHIMNEY_POT)
    if FLOATING_BLOCK in defects:
        b.set_block(CHIMNEY_X, RIDGE, NORTH, CHIMNEY)


def _partitions(b: BuildContext, defects: frozenset[str]) -> None:
    for floor, top in ((GROUND, GROUND_TOP), (UPPER, UPPER_TOP)):
        b.fill(KITCHEN_WALL_X, floor + 1, 1, KITCHEN_WALL_X, top, 10, PARTITION)
        _door(b, KITCHEN_WALL_X, floor + 1, 5, "east")
    b.fill(PANTRY_WALL_X, GROUND + 1, 1, PANTRY_WALL_X, GROUND_TOP, PANTRY_WALL_Z, PARTITION)
    b.fill(1, GROUND + 1, PANTRY_WALL_Z, 3, GROUND_TOP, PANTRY_WALL_Z, PARTITION)
    if SEALED_UNLIT_ROOM not in defects:
        _door(b, PANTRY_WALL_X, GROUND + 1, 2, "west")
        b.set_block(2, GROUND_TOP, 2, HANGING_LANTERN)


def _stair(b: BuildContext, defects: frozenset[str]) -> None:
    for step in range(1, UPPER - GROUND + 1):
        y, z = GROUND + step, NORTH + step
        facing = "north" if STAIR_FACING_WRONG_WAY in defects and z == 2 else "south"
        b.set_block(STAIR_X, y, z, f"{STAIR}[facing={facing}]")
        for under in range(GROUND + 1, y):
            b.set_block(STAIR_X, under, z, STAIR_FILL)
    for x in (STAIR_X - 1, STAIR_X + 1):
        for z in (2, 3):
            b.set_block(x, UPPER + 1, z, FENCE)


def _porch(b: BuildContext, defects: frozenset[str]) -> None:
    x0, x1, z0, z1 = PORCH
    b.fill(x0, GROUND, z0, x1, GROUND, z1, UPPER_FLOOR)
    b.fill(x0, UPPER, z0, x1, UPPER, z1, PORCH_ROOF)
    for x in (x0, x1):
        b.fill(x, GROUND + 1, z1, x, GROUND_TOP, z1, FENCE)
        for z in (z0, z0 + 1):
            b.set_block(x, GROUND + 1, z, FENCE)
    for x in range(x0 + 1, x1):
        if x == DOOR_X:
            continue
        if FENCE_NOT_CONNECTED in defects and x == 5:
            b.set_block(x, GROUND + 1, z1 - 1, FENCE)
            continue
        b.set_block(x, GROUND + 1, z1, FENCE)
    b.set_block(DOOR_X, GROUND_TOP, z0 + 1, HANGING_LANTERN)


def _pantry(b: BuildContext) -> None:
    b.set_block(1, 1, 1, "barrel[facing=up]")
    b.set_block(1, 1, 2, "barrel")
    b.set_block(2, 1, 1, "hay_block")
    b.set_block(3, 1, 1, "cauldron")


def _hall(b: BuildContext) -> None:
    for x in range(3, 6):
        for z in range(6, 9):
            if (x, z) != (4, 7):
                b.set_block(x, 1, z, "red_carpet")
    b.set_block(4, 1, 7, FENCE)
    b.set_block(4, 2, 7, "brown_carpet")
    b.set_block(3, 1, 7, "oak_stairs[facing=west]")
    b.set_block(5, 1, 7, "oak_stairs[facing=east]")
    b.set_block(4, 3, 5, HANGING_LANTERN)
    b.set_block(7, 3, 8, HANGING_LANTERN)
    b.set_block(3, 1, 10, "potted_poppy")
    b.set_block(10, 1, 10, "potted_fern")
    b.set_block(1, 1, 6, "bookshelf")
    b.set_block(1, 1, 7, "bookshelf")


def _kitchen(b: BuildContext) -> None:
    b.set_block(CHIMNEY_X, 1, 1, "furnace[facing=south]")
    b.set_block(12, 1, 1, "smoker[facing=south]")
    b.set_block(13, 1, 3, "crafting_table")
    b.set_block(13, 1, 7, "barrel")
    b.set_block(13, 1, 8, "barrel")
    b.set_block(12, 1, 9, "barrel[facing=up]")
    b.set_block(CHIMNEY_X, 3, 5, HANGING_LANTERN)
    b.set_block(10, 2, 8, "wall_torch[facing=east]")


def _study(b: BuildContext) -> None:
    for z in (4, 5):
        b.fill(1, UPPER + 1, z, 1, UPPER + 2, z, "bookshelf")
    b.set_block(2, UPPER + 1, 6, "lectern[facing=east]")
    b.fill(3, UPPER + 1, 4, 5, UPPER + 1, 6, "red_carpet")
    b.fill(4, 8, 5, 4, 12, 5, CHAIN)
    b.set_block(4, UPPER_TOP, 5, HANGING_LANTERN)
    b.set_block(2, UPPER + 1, 8, LANTERN)
    b.set_block(4, UPPER + 1, 8, "spruce_trapdoor[half=top,facing=south]")
    b.set_block(4, UPPER + 1, 9, "oak_stairs[facing=south]")


def _loft(b: BuildContext) -> None:
    b.set_block(13, UPPER + 1, 2, "barrel[facing=up]")
    b.set_block(13, UPPER + 1, 3, "barrel[facing=up]")
    b.set_block(12, UPPER + 1, 2, "barrel")
    b.set_block(13, UPPER + 2, 2, "barrel")
    b.set_block(12, UPPER + 1, 9, "hay_block")
    b.set_block(13, UPPER + 1, 9, "hay_block")
    b.set_block(13, UPPER + 1, 8, "hay_block")
    b.set_block(13, UPPER + 2, 9, "hay_block")
    b.set_block(CHIMNEY_X, UPPER + 1, 7, LANTERN)
    b.set_block(10, UPPER + 1, 9, "crafting_table")
