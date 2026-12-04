"""A two-storey stone farmhouse with a lower stone barn attached to its east gable.

The house runs east-west under a spruce gable with a stack on its west gable; the barn
crosses it north-south, its gable and big doorway facing the yard, with a hay loft inside.
"""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    Role,
    beam,
    box,
    chimney,
    door,
    dormer,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    replace,
    stair_run,
    light,
    light_rhythm,
    interior_wall,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    stairwell,
    walls,
    weather,
    apron,
)
from baumeister.blueprint import BuildContext
from baumeister.style import Part, default_style

API_VERSION = 1

STYLE = default_style()
WALL = STYLE.materials(Part.WALL)
ROOF = STYLE.materials(Part.ROOF)
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

# The stack in the wall's clean stones only, so no moss climbs to the crown.
CHIMNEY = MaterialSet.of(
    [("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
    trim="andesite_slab",
    accent="stone_bricks",
)
WALL_BLOCKS = ["cobblestone", "mossy_cobblestone", "andesite", "stone", "stone_bricks"]

# Farmhouse: 11 x 7, two storeys of five courses, walls run to y9 for the upper knee wall.
HOUSE_DECK = Region.corners((0, 0, 2), (10, 0, 8))
HOUSE_SHELL = Region.corners((0, 1, 2), (10, 9, 8))
HOUSE_IN = Region.corners((1, 1, 3), (9, 9, 7))
HOUSE_LOWER = Region.corners((0, 1, 2), (10, 5, 8))
# The upper storey is a dark oak frame with plaster infill, over the stone ground floor.
HOUSE_UPPER = Region.corners((0, 6, 2), (10, 9, 8))
PLASTER = "calcite"
GROUND_ROOM = Region.corners((1, 1, 3), (9, 4, 7))
UPPER_DECK = Region.corners((1, 5, 3), (9, 5, 7))
UPPER_ROOM = Region.corners((1, 6, 3), (9, 9, 7))

# Barn: 9 x 11 on the house's east gable, one tall storey with a loft over its south half.
BARN_DECK = Region.corners((10, 0, 0), (18, 0, 10))
BARN_SHELL = Region.corners((10, 1, 0), (18, 6, 10))
BARN_IN = Region.corners((11, 1, 1), (17, 6, 9))
LOFT = Region.corners((11, 5, 6), (17, 5, 9))

# The whole site, chimney batter included, for the apron.
SITE = Region.corners((-3, 0, 0), (18, 0, 10))

STACK = Region.corners((-2, 0, 4), (0, 17, 6))

FRONT_DOOR = (5, 1, 8)
FRONT_BAY = Region.corners((4, 1, 8), (6, 2, 8))
BARN_DOOR = Region.corners((13, 1, 10), (15, 4, 10))
BARN_BAY = Region.corners((12, 1, 10), (16, 4, 10))
BACK_DOOR = (8, 1, 2)
BACK_BAY = Region.corners((7, 1, 2), (9, 2, 2))
# Gaps left in the barn's plinth under its timber posts, so the base course reads in bays.
BARN_POST_BAYS = [
    Region.corners((18, 1, 5), (18, 2, 5)),
    Region.corners((11, 1, 0), (11, 2, 0)),
    Region.corners((17, 1, 0), (17, 2, 0)),
]
HOUSE_ROOF_PLAN = RoofPlan.gable(HOUSE_SHELL)


# Where a window's one shutter leaf stands: one cell out, on the left as seen from outside.
LEAF_OFFSET = {
    Direction.SOUTH: (-1, 1),
    Direction.NORTH: (1, -1),
    Direction.EAST: (1, 1),
    Direction.WEST: (-1, -1),
}


def opening(b, x, y, z, outward, height=2):
    """One framed window in the frame timber, with a single shutter leaf open beside it."""
    hole = Region.corners((x, y, z), (x, y + height - 1, z))
    framed_opening(b, hole, FRAME, outward=outward)
    dx, dz = LEAF_OFFSET[outward]
    for course in range(y, y + height):
        place(b, (x + dx, course, z + dz), f"dark_oak_trapdoor[facing={outward},half=bottom,open=true]")


def build(b: BuildContext) -> None:
    # Ground: turf and subsoil under the whole site, grass filled into the unbuilt corners.
    apron(b, SITE, GROUND, margin=2)
    floor(b, Region.corners((-3, 0, 0), (9, 0, 10)), GROUND)

    # Base courses, before the walls so the walls win where the two rings cross.
    plinth(b, HOUSE_SHELL, PLINTH, reserve=[FRONT_BAY, BACK_BAY])
    plinth(b, BARN_SHELL, PLINTH, reserve=[BARN_BAY, *BARN_POST_BAYS])

    # Barn shell and roof first; the house is written over where the two meet.
    floor(b, BARN_DECK, FLOOR, role=Role.ACCENT)
    walls(b, BARN_SHELL, WALL)
    barn_roof = gable_roof(b, BARN_SHELL, ROOF, ends=WALL)
    # Trimmed now, before the house is built, so its ridge pass never reaches the house roof.
    roof_trim(b, barn_roof, TRIM, fascia=False)

    floor(b, HOUSE_DECK, FLOOR)
    walls(b, HOUSE_SHELL, WALL)
    walls(b, HOUSE_UPPER, PLASTER)
    box(b, HOUSE_IN, "air")
    box(b, BARN_IN, "air")
    # The attic is boarded solid over a ceiling at the eave, so the upper room is a room.
    for x in range(1, 10):
        for z in range(2, 9):
            top = HOUSE_ROOF_PLAN.skin_y(x, z) - 1
            box(b, Region.corners((x, 10, z), (x, top, z)), ROOF, role=Role.SECONDARY)
    house_roof = gable_roof(b, HOUSE_SHELL, ROOF, ends=PLASTER)

    floor(b, UPPER_DECK, FLOOR, role=Role.SECONDARY)
    floor(b, LOFT, FLOOR, role=Role.SECONDARY)

    quoins(b, HOUSE_LOWER, WALL, role=Role.TRIM)
    for corner in HOUSE_UPPER.corners_at():
        pillar(b, corner, FRAME)
    quoins(b, BARN_SHELL, WALL, role=Role.TRIM)

    # The stack on the west gable, opening as the hearth into the hall.
    chimney(b, STACK, CHIMNEY, batter=1, firebox=Direction.EAST, hearth=1)
    hearth(
        b,
        Region.corners((0, 1, 4), (0, 2, 6)),
        MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab"),
        outward=Direction.EAST,
    )

    roof_trim(b, house_roof, TRIM, fascia=False)
    # The house's east verge would hang over the barn slope; the barn roof dies into the gable.
    box(b, Region.corners((11, 10, 1), (11, 15, 9)), "air")

    # Plain spruce slopes with a dark oak course along each eave.
    replace(b, Region.corners((0, 11, 1), (10, 14, 9)), "dark_oak_stairs", "spruce_stairs")
    replace(b, Region.corners((9, 8, 0), (19, 12, 10)), "dark_oak_stairs", "spruce_stairs")
    for eave in (
        Region.corners((0, 10, 1), (10, 10, 1)),
        Region.corners((0, 10, 9), (10, 10, 9)),
        Region.corners((19, 7, 0), (19, 7, 10)),
        Region.corners((9, 7, 0), (9, 7, 1)),
        Region.corners((9, 7, 9), (9, 7, 10)),
    ):
        replace(b, eave, "spruce_stairs", "dark_oak_stairs")

    # Floor-line beams on the house, broken by the posts of the frame.
    for z in (9, 1):
        for x0, x1 in ((0, 3), (7, 10)):
            beam(b, Region.corners((x0, 5, z), (x1, 5, z)), FRAME, role=Role.TRIM)
    # The east gable stands over the barn roof as a stone firewall, in the barn's wall.
    replace(b, Region.corners((10, 10, 2), (10, 14, 8)), PLASTER, WALL)
    # Brackets under the eaves at the corners and the middle.
    for x in (0, 5, 10):
        place(b, (x, 9, 9), "dark_oak_stairs[facing=north,half=top]")
        place(b, (x, 9, 1), "dark_oak_stairs[facing=south,half=top]")

    # House openings.
    door(b, FRONT_DOOR, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners(FRONT_DOOR, (5, 2, 8)), FRAME, outward=Direction.SOUTH, glazing=None)
    for x in range(4, 7):
        place(b, (x, 4, 9), "dark_oak_stairs[facing=north,half=bottom]")
    door(b, BACK_DOOR, Direction.NORTH, "spruce_door")
    framed_opening(b, Region.corners(BACK_DOOR, (8, 2, 2)), FRAME, outward=Direction.NORTH, glazing=None)
    for x in range(7, 10):
        place(b, (x, 4, 1), "dark_oak_stairs[facing=south,half=bottom]")
    for x in (2, 8):
        opening(b, x, 2, 8, Direction.SOUTH)
    opening(b, 2, 2, 2, Direction.NORTH)
    for x in (2, 8):
        opening(b, x, 7, 8, Direction.SOUTH)
        opening(b, x, 7, 2, Direction.NORTH)

    # Barn openings: the big doorway and the loft door over it, windows down the east side.
    doorway(b, BARN_DOOR, FRAME)
    framed_opening(
        b,
        Region.corners((14, 6, 10), (14, 7, 10)),
        FRAME,
        outward=Direction.SOUTH,
        glazing=None,
        shutters="dark_oak_trapdoor",
        sill=False,
    )
    opening(b, 14, 2, 0, Direction.NORTH)
    for z in (3, 7):
        opening(b, 18, 2, z, Direction.EAST)
    # A hay hood at the barn's east eave: stone cheeks, a boarded loft door, no overhang past it.
    dormer(
        b,
        Region.corners((19, 8, 4), (19, 9, 6)),
        ROOF,
        outward=Direction.EAST,
        walls=WALL,
        glazing="dark_oak_planks",
        overhang=0,
    )
    # The hoist beam standing out under the hay door.
    beam(b, Region.corners((20, 7, 5), (20, 7, 5)), FRAME)
    # Timber posts standing proud of the barn's east side and north gable.
    for z in (1, 5, 9):
        pillar(b, Region.corners((19, 3, z), (19, 6, z)), FRAME)
    for x in (11, 17):
        pillar(b, Region.corners((x, 3, -1), (x, 7, -1)), FRAME)

    # Through the shared wall, kitchen to barn.
    doorway(b, Region.corners((10, 1, 4), (10, 2, 4)), FRAME)
    door(b, (10, 1, 4), Direction.EAST, "spruce_door")

    # House interior: stair along the north wall, table, counter, bed, lights.
    stairwell(
        b,
        Region.corners((3, 1, 3), (7, 5, 3)),
        "spruce_stairs",
        facing=Direction.EAST,
        railing="dark_oak_fence",
    )
    furnish(
        b,
        Region.corners((2, 1, 5), (3, 2, 7)),
        MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE,
        facing=Direction.NORTH,
    )
    furnish(
        b,
        Region.corners((9, 1, 6), (9, 2, 7)),
        MaterialSet.of([("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER,
        facing=Direction.WEST,
    )
    light_rhythm(b, GROUND_ROOM, "lantern[hanging=true]", pitch=4)
    # The cooking corner beside the chimney breast.
    place(b, (1, 1, 3), "smoker[facing=east]")
    place(b, (2, 1, 3), "crafting_table")
    furnish(
        b,
        Region.corners((1, 6, 6), (3, 6, 7)),
        MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED,
        facing=Direction.EAST,
    )
    furnish(
        b,
        Region.corners((9, 6, 5), (9, 7, 7)),
        MaterialSet.of([("barrel", 1), ("bookshelf", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER,
        facing=Direction.WEST,
    )
    light_rhythm(b, UPPER_ROOM, "wall_torch", pitch=4)

    # Barn interior: lights first, so the flight to the loft is laid over any torch in its way.
    light_rhythm(b, Region.corners((11, 1, 1), (17, 3, 5)), "wall_torch", pitch=4)
    stair_run(
        b,
        Region.corners((11, 1, 1), (11, 5, 5)),
        "spruce_stairs",
        facing=Direction.SOUTH,
        stringer="spruce_planks",
    )
    for z in (2, 5):
        interior_wall(b, Region.corners((15, 1, z), (17, 1, z)), "dark_oak_fence")
    for cell in ((17, 1, 1), (17, 1, 3), (16, 1, 3), (17, 1, 4)):
        place(b, cell, "hay_block")
    place(b, (13, 1, 1), "composter")
    # A gated stall with its trough.
    place(b, (14, 1, 3), "dark_oak_fence")
    place(b, (14, 1, 4), "spruce_fence_gate[facing=west]")
    place(b, (15, 1, 4), "water_cauldron")
    # A rail along the loft edge, open where the stair lands at its west end.
    for x in range(12, 18):
        place(b, (x, 6, 6), "dark_oak_fence")
    place(b, (15, 1, 1), "barrel")
    place(b, (16, 1, 1), "barrel")
    for cell in ((16, 6, 9), (17, 6, 9), (17, 6, 8), (17, 7, 9), (11, 6, 9), (12, 6, 9), (11, 6, 8)):
        place(b, cell, "hay_block")
    light_rhythm(b, Region.corners((11, 1, 6), (17, 4, 9)), "lantern[hanging=true]", pitch=4)

    # Paths from the house door and the barn doors out to the edge of the apron.
    floor(b, Region.corners((4, 0, 10), (6, 0, 12)), GROUND, role=Role.TRIM)
    floor(b, Region.corners((13, 0, 11), (15, 0, 12)), GROUND, role=Role.TRIM)

    # Weathering: the damp foot of the walls, moss at the eaves, damp ground at the wall foot.
    for find, into in (("mossy_cobblestone", "cobblestone"), ("mossy_stone_bricks", "stone_bricks")):
        replace(b, Region.corners((-3, 4, -1), (19, 17, 11)), find, into)
    for shell in (HOUSE_SHELL, BARN_SHELL):
        foot = Region.corners(shell.min, (shell.max.x, shell.min.y + 1, shell.max.z))
        weather(b, foot, WALL, role=Role.SECONDARY, chance=0.6, cluster=2, find=WALL_BLOCKS)
    # Moss in uneven clumps where the eaves drip and in the valleys against the house.
    for clump in (
        Region.corners((1, 10, 1), (3, 10, 1)),
        Region.corners((2, 11, 2), (2, 11, 2)),
        Region.corners((7, 10, 9), (9, 10, 9)),
        Region.corners((8, 11, 8), (8, 11, 8)),
        Region.corners((19, 7, 1), (19, 7, 3)),
        Region.corners((9, 7, 1), (10, 8, 1)),
        Region.corners((9, 7, 9), (9, 7, 10)),
    ):
        weather(b, clump, ROOF, role=Role.ACCENT, chance=1.0, cluster=0, reshape=True,
                find=["dark_oak_stairs", "spruce_stairs"])
    # Damp ground only in the strip at the wall foot, in clumps.
    for strip in (
        Region.corners((-4, 0, 0), (8, 0, 0)),
        Region.corners((-4, 0, 10), (8, 0, 10)),
        Region.corners((-4, 0, 0), (-4, 0, 10)),
        Region.corners((8, 0, -2), (20, 0, -2)),
        Region.corners((16, 0, 12), (20, 0, 12)),
        Region.corners((20, 0, -2), (20, 0, 12)),
    ):
        weather(b, strip, GROUND, role=Role.ACCENT, chance=0.5, cluster=2, find="grass_block")
    # Cracked joints in the dressed stone at the corners and round the openings.
    for shell in (HOUSE_LOWER, BARN_SHELL):
        weather(b, shell, WALL, role=Role.ACCENT, chance=0.15, cluster=1, find="stone_bricks")
