"""A stone cottage with a mossy stone roof, a loft, a west chimney and a rear woodstore."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Role,
    apron,
    chimney,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    lean_to,
    light,
    light_rhythm,
    place,
    plinth,
    quoins,
    replace,
    roof_trim,
    stairwell,
    walls,
    weather,
    window_row,
)
from baumeister.blueprint import BuildContext
from baumeister.style import Part, default_style

API_VERSION = 1

STYLE = default_style()
WALL = STYLE.materials(Part.WALL)
# The wall table less its mossy stone above the damp courses, so ageing sits low and the
# mossy roof reads as its own plane over clean grey walls.
WALL_BODY = MaterialSet.of(
    [("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
    secondary=[("mossy_cobblestone", 3), ("cobbled_deepslate", 2), ("tuff", 1)],
    trim=[("stone_bricks", 4), ("mossy_stone_bricks", 2)],
    accent="cracked_stone_bricks",
)
ROOF = STYLE.materials(Part.ROOF, alternate="stone")
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

SHUTTERS = "dark_oak_trapdoor"
PITCH = 1
OVERHANG = 1

# 13 x 9 footprint, flag deck at y=0, walls y=1..7, loft deck at y=5.
FOOTPRINT = Region.sized((0, 0, 0), width=13, height=1, length=9)
SHELL = Region.sized((0, 1, 0), width=13, height=7, length=9)
HALL_ROOM = Region.corners((1, 1, 1), (11, 5, 7))
LOFT_DECK = Region.corners((1, 5, 1), (11, 5, 7))
LOFT_ROOM = Region.corners((1, 6, 1), (11, 7, 7))

# Openings.
DOOR_AT = (6, 1, 8)
DOOR_HOLE = Region.corners((6, 1, 8), (6, 2, 8))
DOOR_BAY = DOOR_HOLE.outset(1, y=0, z=0)
SOUTH_BAND = Region.corners((0, 3, 8), (12, 4, 8))
SOUTH_LOFT_BAND = Region.corners((0, 6, 8), (12, 7, 8))
EAST_GROUND_WINDOW = Region.corners((12, 3, 4), (12, 4, 4))
EAST_LOFT_WINDOW = Region.corners((12, 7, 4), (12, 8, 4))

# Asymmetry: chimney stack straddling the west gable, catslide woodshed on the north wall.
STACK = Region.corners((-2, 0, 3), (0, 16, 5))
FIREPLACE = Region.corners((0, 1, 3), (0, 3, 5))
# A catslide woodshed on the north wall, its roof running on from the main eave.
WOODSTORE_FACE = Region.corners((8, 1, 0), (11, 8, 0))
WOODSTORE_BAY = Region.corners((7, 3, 0), (12, 4, 0))
NORTH_BAND = Region.corners((0, 3, 0), (12, 4, 0))
NORTH_LOFT_BAND = Region.corners((0, 6, 0), (12, 7, 0))
# A stone-sided porch over the front door, its roof running on from the main eave.
PORCH_FACE = Region.corners((4, 1, 8), (8, 8, 8))

# Stair along the north wall climbing east, top tread in the loft deck.
FLIGHT = Region.corners((4, 1, 1), (8, 5, 1))

# Dormers over the loft, their faces on the eave line one course above the skin.
SOUTH_DORMERS = (Region.corners((1, 9, 9), (3, 10, 9)), Region.corners((9, 9, 9), (11, 10, 9)))
NORTH_DORMER = Region.corners((5, 9, -1), (7, 10, -1))

# Moss: heavy along both eaves.
NORTH_EAVE = Region.corners((-1, 8, -1), (13, 9, 0))
SOUTH_EAVE = Region.corners((-1, 8, 8), (13, 9, 9))
# Rain barrel against the east plinth.
BUTT = (14, 1, 6)


def build(b: BuildContext) -> None:
    # Ground and decks.
    apron(b, FOOTPRINT, GROUND, margin=2, path=Direction.SOUTH, path_width=3, reserve=DOOR_BAY)
    floor(b, FOOTPRINT, FLOOR)
    walls(b, SHELL, WALL_BODY)
    floor(b, LOFT_DECK, FLOOR, role=Role.SECONDARY)

    # Roof: mossy stone skin, stone gable ends, dark oak edges.
    roof = gable_roof(b, SHELL, ROOF, pitch=PITCH, overhang=OVERHANG, ends=WALL_BODY)
    replace(b, roof, "cobblestone_stairs", "mossy_cobblestone_stairs")
    roof_trim(b, roof, TRIM)

    # Depth on the walls.
    plinth(b, SHELL, PLINTH, courses=1, reserve=DOOR_BAY)
    quoins(b, SHELL, WALL, role=Role.TRIM, reserve=DOOR_BAY)

    # Openings.
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None)
    window_row(b, SOUTH_BAND, FRAME, outward=Direction.SOUTH, reserve=DOOR_BAY, shutters=SHUTTERS)
    window_row(b, SOUTH_LOFT_BAND, FRAME, outward=Direction.SOUTH, reserve=DOOR_BAY, shutters=SHUTTERS)
    window_row(b, NORTH_BAND, FRAME, outward=Direction.NORTH, reserve=WOODSTORE_BAY, shutters=SHUTTERS)
    window_row(b, NORTH_LOFT_BAND, FRAME, outward=Direction.NORTH, reserve=WOODSTORE_BAY.moved(y=3), shutters=SHUTTERS)
    framed_opening(b, EAST_GROUND_WINDOW, FRAME, outward=Direction.EAST, shutters=SHUTTERS)
    framed_opening(b, EAST_LOFT_WINDOW, FRAME, outward=Direction.EAST, shutters=SHUTTERS)

    # Massing additions.
    lean_to(b, WOODSTORE_FACE, TRIM, outward=Direction.NORTH, depth=2, posts=FRAME, plate=False,
            ends=WALL_BODY)
    for x in (9, 10):
        for y in (1, 2):
            place(b, (x, y, -1), "spruce_log[axis=x]")
    lean_to(b, PORCH_FACE, TRIM, outward=Direction.SOUTH, depth=2, posts=FRAME, plate=False,
            ends=WALL_BODY)
    for face in SOUTH_DORMERS:
        dormer(b, face, ROOF, outward=Direction.SOUTH, walls=WALL_BODY)
    dormer(b, NORTH_DORMER, ROOF, outward=Direction.NORTH, walls=WALL_BODY)
    chimney(b, STACK, MaterialSet.of(WALL, trim="cobbled_deepslate_slab"), firebox=Direction.EAST,
            hearth=1, batter=1)
    hearth(b, FIREPLACE, MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate",
                                        trim="dark_oak_slab"), outward=Direction.EAST)

    # Interior: stair, hall furniture, loft bedroom, light.
    stairwell(b, FLIGHT, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence")
    furnish(b, Region.corners((2, 1, 5), (3, 2, 7)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.NORTH)
    furnish(b, Region.corners((11, 1, 2), (11, 2, 6)),
            MaterialSet.of([("barrel", 2), ("crafting_table", 1), ("smoker", 1)],
                           secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, HALL_ROOM, "lantern[hanging=true]", pitch=4)
    furnish(b, Region.corners((1, 6, 5), (3, 6, 6)),
            MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
            cluster=Cluster.BED, facing=Direction.EAST)
    place(b, BUTT, "barrel")
    place(b, (BUTT[0], BUTT[1] + 1, BUTT[2]), "barrel")
    place(b, (11, 6, 1), "barrel")
    place(b, (11, 6, 2), "barrel")
    light(b, (2, 6, 1), "lantern")
    light(b, (11, 6, 7), "lantern")

    # Weathering: damp at the foot, moss heavy along both eaves.
    weather(b, Region.corners((0, 1, 0), (12, 2, 8)), WALL, chance=0.35, cluster=2,
            find=list(WALL_BODY.blocks()), role=Role.SECONDARY)
    weather(b, NORTH_EAVE, ROOF, chance=0.55, cluster=1, reshape=True,
            find=list(ROOF.blocks()), role=Role.ACCENT)
    weather(b, SOUTH_EAVE, ROOF, chance=0.55, cluster=1, reshape=True,
            find=list(ROOF.blocks()), role=Role.ACCENT)
    weather(b, Region.corners((-4, 0, -3), (16, 0, 11)), GROUND, chance=0.3, cluster=2,
            find="grass_block", role=Role.ACCENT)
