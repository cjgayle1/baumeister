"""A tavern: a stone ground-floor common room under a half-timbered upper storey of guest rooms."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    apron,
    beam,
    box,
    ceiling,
    chimney,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    interior_wall,
    lean_to,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    replace,
    roof_trim,
    stairwell,
    walls,
    weather,
)
from baumeister.api import Role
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
# Plaster infill for the timber upper storey and its gables (prose.never allows it only there).
PLASTER = MaterialSet.of("calcite")
OUTSHOT_ROOF = MaterialSet.of([("spruce_stairs", 5), ("dark_oak_stairs", 2)], secondary="dark_oak_slab")
# The roof field laid in clean spruce; the style's dark oak share goes into continuous edge runs:
# the eave course, the stairs over each gable, and roof_trim's barge boards and ridge.
ROOF_FIELD = MaterialSet.of("spruce_stairs", secondary=ROOF.blocks(Role.SECONDARY), trim=ROOF.blocks(Role.TRIM))
# The stack in the wall's stone without the mossy share, which weather() puts back at its foot only.
STACK_STONE = MaterialSet.of([("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
                             secondary="cobbled_deepslate", trim="stone_bricks", accent="stone_bricks")
HEARTH = MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab")
DORMER_ROOF = MaterialSet.of("spruce_stairs", trim="dark_oak_slab")

# Footprint 13 x 9, ridge east-west.
X0, X1, Z0, Z1 = 0, 12, 0, 8
DECK = Region.corners((X0, 0, Z0), (X1, 0, Z1))
GROUND_WALLS = Region.corners((X0, 1, Z0), (X1, 5, Z1))
UPPER_WALLS = Region.corners((X0, 6, Z0), (X1, 9, Z1))
SHELL = Region.corners((X0, 1, Z0), (X1, 9, Z1))
SITE = Region.corners((X0, 0, Z0), (X1, 9, Z1))

COMMON = Region.corners((1, 1, 1), (11, 4, 7))
UPPER_DECK = Region.corners((1, 5, 1), (11, 5, 7))
LOFT_DECK = Region.corners((1, 10, 0), (11, 10, 8))

DOOR_AT = (6, 1, Z1)
DOOR = Region.corners((6, 1, Z1), (6, 2, Z1))
DOOR_BAY = Region.corners((5, 1, Z1), (7, 3, Z1))

STAIR = Region.corners((6, 1, 1), (10, 5, 1))
LOFT_STAIR = Region.corners((6, 6, 3), (10, 10, 3))
ROOF_PLAN = RoofPlan.gable(SHELL, pitch=1, overhang=1)
STACK = Region.corners((-2, 0, 3), (0, ROOF_PLAN.ridge_y + 3, 5))
FIREPLACE = Region.corners((0, 1, 3), (0, 2, 5))
OUTSHOT_FACE = Region.corners((X1, 1, 2), (X1, 5, 6))

# Windows line up storey over storey: south bays over the two south guest rooms, north over the
# north-west room and the corridor.
SOUTH_BAYS = (3, 9)
NORTH_BAYS = (2, 8)
# Flush dark oak posts in the plaster at the corners and on the partition lines.
UPPER_POSTS = ((X0, Z0), (X1, Z0), (X0, Z1), (X1, Z1), (6, Z1), (4, Z0), (X1, 4))
# Upside-down stair brackets: corbels under the floor beam and under the eave.
LONG_BRACKETS = (0, 6, 12)
GABLE_BRACKETS = (0, 4, 8)


def shell(b: BuildContext) -> None:
    floor(b, DECK, FLOOR)
    walls(b, GROUND_WALLS, WALL)
    walls(b, UPPER_WALLS, PLASTER)
    for x, z in UPPER_POSTS:
        pillar(b, Region.corners((x, 6, z), (x, 9, z)), FRAME)
    floor(b, UPPER_DECK, FLOOR, role=Role.SECONDARY)


def ground(b: BuildContext) -> None:
    apron(b, SITE, GROUND, margin=2, path=Direction.SOUTH, path_width=3)
    plinth(b, GROUND_WALLS, PLINTH, courses=1, reserve=DOOR_BAY)
    quoins(b, GROUND_WALLS, WALL, role=Role.TRIM)
    for x in (4, 10):
        pillar(b, Region.corners((x, 1, Z0 - 2), (x, 2, Z0 - 1)), PLINTH)
        pillar(b, Region.corners((x, 3, Z0 - 1), (x, 4, Z0 - 1)), WALL, role=Role.TRIM)


def openings(b: BuildContext) -> None:
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    for x in SOUTH_BAYS:
        for y in (2, 7):
            framed_opening(b, Region.corners((x, y, Z1), (x, y + 1, Z1)), FRAME,
                           outward=Direction.SOUTH, shutters="dark_oak_trapdoor")
    for x in NORTH_BAYS:
        for y in (2, 7):
            framed_opening(b, Region.corners((x, y, Z0), (x, y + 1, Z0)), FRAME,
                           outward=Direction.NORTH, shutters="dark_oak_trapdoor")
    framed_opening(b, Region.corners((X1, 7, 6), (X1, 8, 6)), FRAME, outward=Direction.EAST,
                   shutters="dark_oak_trapdoor")


def timbering(b: BuildContext) -> None:
    beam(b, Region.corners((X0, 5, Z1 + 1), (X1, 5, Z1 + 1)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((X0, 5, Z0 - 1), (X1, 5, Z0 - 1)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((X0 - 1, 5, Z0), (X0 - 1, 5, Z1)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((X1 + 1, 5, Z0), (X1 + 1, 5, Z1)), FRAME, role=Role.TRIM)
    for x in LONG_BRACKETS:
        for y in (4, 9):
            place(b, (x, y, Z1 + 1), "dark_oak_stairs[half=top]", facing=Direction.NORTH)
            place(b, (x, y, Z0 - 1), "dark_oak_stairs[half=top]", facing=Direction.SOUTH)
    for z in GABLE_BRACKETS:
        place(b, (X1 + 1, 9, z), "dark_oak_stairs[half=top]", facing=Direction.WEST)
    for z in (0, 8):
        place(b, (X0 - 1, 9, z), "dark_oak_stairs[half=top]", facing=Direction.EAST)


def roof(b: BuildContext) -> None:
    skin = gable_roof(b, SHELL, ROOF_FIELD, pitch=1, overhang=1, ends=PLASTER)
    eave_course = Region.corners((skin.min.x, skin.min.y, skin.min.z), (skin.max.x, skin.min.y, skin.max.z))
    replace(b, eave_course, "spruce_stairs", "dark_oak_stairs")
    for x in (X0, X1):
        replace(b, Region.corners((x, skin.min.y, skin.min.z), (x, skin.max.y, skin.max.z)),
                "spruce_stairs", "dark_oak_stairs")
    roof_trim(b, skin, TRIM, fascia=False)
    # One dormer a slope, staggered so the two short ridges never meet over the main one.
    for x, z, outward in ((6, Z1 + 1, Direction.SOUTH), (8, Z0 - 1, Direction.NORTH)):
        base = ROOF_PLAN.skin_y(x, z) + 1
        dormer(b, Region.corners((x - 1, base, z), (x + 1, base + 1, z)), DORMER_ROOF,
               outward=outward, walls="dark_oak_planks", overhang=0)
    framed_opening(b, Region.corners((X1, 11, 4), (X1, 11, 4)), FRAME, outward=Direction.EAST,
                   shutters="dark_oak_trapdoor")
    chimney(b, STACK, STACK_STONE, batter=1, firebox=Direction.EAST, hearth=1)
    hearth(b, FIREPLACE, HEARTH, outward=Direction.EAST)
    lean_to(b, OUTSHOT_FACE, OUTSHOT_ROOF, outward=Direction.EAST, depth=3, posts=FRAME, plate=False)
    eaves = Region.corners((skin.min.x, skin.min.y, skin.min.z), (skin.max.x, skin.min.y + 1, skin.max.z))
    weather(b, eaves, ROOF, chance=0.12, cluster=1, reshape=True, role=Role.ACCENT, find=list(ROOF.blocks()))


def common_room(b: BuildContext) -> None:
    stairwell(b, STAIR, "spruce_stairs", facing=Direction.EAST, railing="spruce_fence")
    # The bar: casks racked on the east wall under a shelf, a keeper's aisle, and a counter
    # standing free at x 9 with a gap at its north end to get behind it.
    furnish(b, Region.corners((11, 1, 3), (11, 2, 7)),
            MaterialSet.of([("barrel", 3), ("smoker", 1)], secondary="dark_oak_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    beam(b, Region.corners((9, 1, 4), (9, 1, 7)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((9, 2, 4), (9, 2, 7)), "spruce_slab")
    table = MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs")
    furnish(b, Region.corners((2, 1, 5), (3, 2, 7)), table, cluster=Cluster.TABLE, facing=Direction.NORTH)
    furnish(b, Region.corners((2, 1, 1), (3, 2, 3)), table, cluster=Cluster.TABLE, facing=Direction.SOUTH)
    light_rhythm(b, COMMON, "lantern[hanging=true]", pitch=4)


def guest_rooms(b: BuildContext) -> None:
    ceiling(b, LOFT_DECK, FLOOR, role=Role.SECONDARY)
    # Corridor along the north from the stairhead; the north-west room behind a partition at x 4,
    # two rooms along the south behind the partition at z 4, split at x 6.
    interior_wall(b, Region.corners((1, 6, 4), (11, 9, 4)), "spruce_planks")
    interior_wall(b, Region.corners((4, 6, 1), (4, 9, 3)), "spruce_planks")
    interior_wall(b, Region.corners((6, 6, 5), (6, 9, 7)), "spruce_planks")
    door(b, (4, 6, 3), Direction.WEST, "spruce_door")
    door(b, (5, 6, 4), Direction.SOUTH, "spruce_door")
    door(b, (9, 6, 4), Direction.SOUTH, "spruce_door")
    bed = MaterialSet.of("red_bed", secondary="barrel")
    furnish(b, Region.corners((1, 6, 6), (2, 6, 7)), bed, cluster=Cluster.BED, facing=Direction.NORTH)
    furnish(b, Region.corners((10, 6, 6), (11, 6, 7)), bed, cluster=Cluster.BED, facing=Direction.NORTH)
    furnish(b, Region.corners((1, 6, 1), (2, 6, 2)), bed, cluster=Cluster.BED, facing=Direction.SOUTH)
    for at in ((3, 9, 6), (9, 9, 6), (2, 9, 3), (11, 9, 2)):
        light(b, at, "lantern[hanging=true]")
    # A small table under each window with a candle on it, and a stool beside the two larger ones.
    for table_at, stool_at, stool_facing in (((3, 6, 7), (4, 6, 7), Direction.EAST),
                                             ((9, 6, 7), (8, 6, 7), Direction.WEST),
                                             ((3, 6, 1), None, None)):
        place(b, table_at, "spruce_slab[type=top]")
        light(b, (table_at[0], 7, table_at[2]), "candle")
        if stool_at:
            place(b, stool_at, "spruce_stairs", facing=stool_facing)
    # The loft over the rooms is the tavern's store: a flight up from the corridor, casks and fodder
    # stacked by the stairhead, a lamp in each dormer.
    stairwell(b, LOFT_STAIR, "spruce_stairs", facing=Direction.EAST, railing="spruce_fence")
    for at in ((6, 11, 7), (8, 11, 0)):
        light(b, at, "lantern")
    for at in ((10, 11, 4), (11, 11, 5), (11, 11, 6), (10, 11, 6), (11, 12, 6)):
        place(b, at, "barrel")
    for at in ((10, 11, 5), (9, 11, 6)):
        place(b, at, "hay_block")


def outside(b: BuildContext) -> None:
    box(b, Region.corners((X1 + 1, 0, 2), (X1 + 3, 0, 6)), FLOOR, role=Role.ACCENT)
    place(b, (X1 + 1, 1, 3), "barrel")
    place(b, (X1 + 1, 1, 4), "barrel")
    place(b, (X1 + 1, 2, 4), "barrel")
    place(b, (8, 3, Z1 + 1), "spruce_wall_hanging_sign", facing=Direction.SOUTH)
    light(b, (4, 3, Z1 + 1), "wall_torch", facing=Direction.SOUTH)
    weather(b, Region.corners((X0 - 3, 1, Z0 - 1), (X1 + 1, 2, Z1 + 1)), WALL, chance=0.4, cluster=2,
            role=Role.SECONDARY, find=list(WALL.blocks()) + list(STACK_STONE.blocks()))
    # Damp soil in a band at the foot of the shaded north and west walls only.
    for strip in (Region.corners((X0 - 2, 0, Z0 - 2), (X1 + 2, 0, Z0 - 2)),
                  Region.corners((X0 - 2, 0, Z0 - 2), (X0 - 2, 0, Z1 + 2))):
        weather(b, strip, GROUND, chance=0.5, cluster=1, role=Role.ACCENT, find="grass_block")


def build(b: BuildContext) -> None:
    shell(b)
    ground(b)
    openings(b)
    timbering(b)
    roof(b)
    common_room(b)
    guest_rooms(b)
    outside(b)
