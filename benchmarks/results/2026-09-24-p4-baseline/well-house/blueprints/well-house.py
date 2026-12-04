"""A stone well house over a windlassed well, with a small stone storage shed beside it."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Role,
    apron,
    beam,
    box,
    RoofPlan,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    light,
    lean_to,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    walls,
    weather,
    window_row,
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

SHUTTER = "dark_oak_trapdoor"
WALL_BODY = ["cobblestone", "mossy_cobblestone", "andesite", "stone"]
ROOF_SKIN = ["spruce_stairs", "dark_oak_stairs"]
LEAN_TO_ROOF = MaterialSet.of([("spruce_stairs", 5), ("dark_oak_stairs", 2)], secondary="dark_oak_slab")

# The well house: 11 x 7, ridge east-west, five courses of wall so the well has headroom.
# The south side is an open arcade on dark oak posts, so the well is seen from the yard.
WH_DECK = Region.corners((0, 0, 0), (10, 0, 6))
WH = Region.corners((0, 1, 0), (10, 5, 6))
ARCADE = Region.corners((1, 1, 6), (9, 3, 6))
ARCADE_POSTS = [Region.corners((x, 1, 6), (x, 3, 6)) for x in (3, 7)]
ARCADE_HEAD = Region.corners((1, 4, 6), (9, 4, 6))
WH_ENTRY_BAY = Region.corners((3, 1, 6), (7, 3, 6))
NORTH_BUTTRESS_X = 5

# The well: a 3 x 3 kerb round a 1 x 1 shaft at the centre of the room.
KERB = Region.corners((4, 1, 2), (6, 1, 4))
KERB_CAP = KERB.moved(y=1)
SHAFT = Region.corners((5, 0, 3), (5, 0, 3))
SHAFT_LINING = Region.corners((4, -3, 2), (6, 0, 4))
WATER = (5, -1, 3)
WINDLASS_POSTS = [Region.corners((4, 2, 3), (4, 2, 3)), Region.corners((6, 2, 3), (6, 2, 3))]
WINDLASS = Region.corners((3, 3, 3), (7, 3, 3))

# The shed: 5 x 7, ridge north-south, door on its south gable, standing clear of the
# well house and three courses lower at the ridge.
SH_DECK = Region.corners((15, 0, 2), (19, 0, 8))
SH = Region.corners((15, 1, 2), (19, 4, 8))
SH_LOFT = Region.corners((16, 4, SH.min.z + 1), (18, 4, SH.max.z - 1))
SH_DOOR = (17, 1, SH.max.z)
# The yard path joining the well-house path to the shed door.
LINK = [Region.corners((7, 0, 8), (14, 0, 8)), Region.corners((13, 0, 9), (16, 0, 9))]


def build(b: BuildContext) -> None:
    # Ground first, so every later call stands on it.
    apron(b, Region.corners((0, 0, 0), (10, 5, 6)), GROUND, margin=2, depth=5, path=Direction.SOUTH)
    apron(b, SH_DECK, GROUND, margin=2, depth=5, path=Direction.SOUTH)
    for strip in LINK:
        weather(b, strip, GROUND, role=Role.TRIM, chance=1.0, cluster=0, find="grass_block", reshape=True)

    well_house(b)
    shed(b)

    # Damp at the wall foot, in clumps.
    for site in (WH, SH):
        ring = Region.corners((site.min.x - 1, 0, site.min.z - 1), (site.max.x + 1, 0, site.max.z + 1))
        weather(b, ring, GROUND, role=Role.ACCENT, chance=0.4, cluster=2, find="grass_block")


def well_house(b: BuildContext) -> None:
    floor(b, WH_DECK, FLOOR)
    walls(b, WH, WALL)
    quoins(b, WH, WALL, role=Role.TRIM)
    plinth(b, WH, PLINTH, courses=1, reserve=WH_ENTRY_BAY)
    weather(b, Region.corners((0, 1, 0), (10, 2, 6)), WALL, role=Role.SECONDARY,
            chance=0.45, cluster=2, find=WALL_BODY)

    # The open south arcade: posts and a head beam, the whole front open to the well.
    box(b, ARCADE, "air")
    for post in ARCADE_POSTS:
        pillar(b, post, FRAME)
    beam(b, ARCADE_HEAD, "stripped_dark_oak_log[axis=x]")

    # A stepped buttress mid-north, and a rain barrel at the west gable.
    pillar(b, Region.corners((NORTH_BUTTRESS_X, 1, -1), (NORTH_BUTTRESS_X, 4, -1)), WALL, role=Role.TRIM)
    pillar(b, Region.corners((NORTH_BUTTRESS_X, 1, -2), (NORTH_BUTTRESS_X, 2, -2)), WALL, role=Role.TRIM)
    place(b, (NORTH_BUTTRESS_X, 3, -2), "stone_brick_slab[type=bottom]")
    place(b, (-2, 1, 5), "barrel[facing=up]")
    place(b, (-2, 2, 5), "barrel[facing=up]")
    window_row(b, Region.corners((0, 2, 0), (10, 3, 0)), FRAME, outward=Direction.NORTH, shutters=SHUTTER)
    window_row(b, Region.corners((0, 2, 0), (0, 3, 6)), FRAME, outward=Direction.WEST, shutters=SHUTTER)
    window_row(b, Region.corners((10, 2, 0), (10, 3, 6)), FRAME, outward=Direction.EAST, shutters=SHUTTER)

    # Tie beams across the room at the wall head.
    for x in (2, 8):
        beam(b, Region.corners((x, 5, 1), (x, 5, 5)), "stripped_dark_oak_log[axis=z]")

    the_well(b)

    # A bench on the west wall, and water drawn off into cauldrons beside the ring.
    for z in (2, 3, 4):
        place(b, (1, 1, z), "spruce_stairs[facing=west]")
    place(b, (7, 1, 2), "water_cauldron[level=3]")
    place(b, (7, 1, 4), "cauldron")
    place(b, (9, 1, 1), "barrel[facing=up]")
    light_rhythm(b, Region.corners((1, 1, 1), (9, 3, 5)), "wall_torch", pitch=4)

    roof = gable_roof(b, WH, ROOF, pitch=1, overhang=1, ends=WALL)
    roof_trim(b, roof, TRIM)
    for z in (roof.min.z, roof.max.z):
        eave = Region.corners((roof.min.x, roof.min.y, z), (roof.max.x, roof.min.y + 1, z))
        weather(b, eave, ROOF, role=Role.ACCENT, chance=0.3, cluster=2, find=ROOF_SKIN, reshape=True)


def the_well(b: BuildContext) -> None:
    box(b, SHAFT_LINING, "cobbled_deepslate")
    box(b, SHAFT, "air")
    place(b, WATER, "water_cauldron[level=3]")
    walls(b, KERB, WALL, role=Role.TRIM)
    walls(b, KERB_CAP, "stone_brick_slab[type=bottom]")
    for post in WINDLASS_POSTS:
        pillar(b, post, FRAME)
    beam(b, WINDLASS, "stripped_dark_oak_log[axis=x]")
    # The rope down the shaft: a chain hung from the windlass, carried on below by hand
    # because place() will not hang a chain from a chain.
    place(b, (5, 2, 3), "iron_chain")
    for y in (1, 0):
        b.set_block(5, y, 3, "iron_chain")
    # Lanterns hung from the windlass ends, lighting the ring.
    for x in (WINDLASS.min.x, WINDLASS.max.x):
        light(b, (x, 2, 3), "lantern[hanging=true]")


def shed(b: BuildContext) -> None:
    floor(b, SH_DECK, FLOOR, role=Role.ACCENT)
    walls(b, SH, WALL)
    for post in SH.corners_at():
        pillar(b, post, FRAME)
    weather(b, Region.corners((15, 1, SH.min.z), (19, 2, SH.max.z)), WALL, role=Role.SECONDARY,
            chance=0.45, cluster=2, find=WALL_BODY)

    # The door in a stone front, under a dark oak lintel only, so it reads as framed.
    doorway(b, Region.corners((17, 1, SH.max.z), (17, 2, SH.max.z)), FRAME, jambs=False)
    door(b, SH_DOOR, Direction.SOUTH, "spruce_door")
    window_row(b, Region.corners((15, 2, SH.min.z), (19, 2, SH.min.z)), FRAME, outward=Direction.NORTH, shutters=SHUTTER)
    window_row(b, Region.corners((15, 2, SH.min.z), (15, 2, SH.max.z)), FRAME, outward=Direction.WEST, shutters=SHUTTER)

    # Stores: a counter of barrels on the west wall, hay and tools on the east.
    z0 = SH.min.z
    furnish(b, Region.corners((16, 1, z0 + 1), (16, 2, z0 + 5)),
            MaterialSet.of([("barrel", 3), ("chest", 1)], secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.EAST)
    for cell in ((18, 1, z0 + 1), (18, 2, z0 + 1), (18, 1, z0 + 2)):
        place(b, cell, "hay_block")
    place(b, (18, 1, z0 + 5), "grindstone[face=floor,facing=north]")
    light(b, (16, 3, z0 + 3), "lantern")
    # A boarded ceiling at the wall head, packed solid up to the roof skin so the void
    # over the store is not a room of its own.
    plan = RoofPlan.gable(SH)
    for cell in SH_LOFT.cells():
        box(b, Region.corners(cell, (cell.x, plan.skin_y(cell.x, cell.z) - 1, cell.z)), FLOOR,
            role=Role.SECONDARY)
    # Timber wall plates along both eaves, closing the course between wall head and skin.
    for x in (SH.min.x, SH.max.x):
        beam(b, Region.corners((x, SH.max.y + 1, SH.min.z), (x, SH.max.y + 1, SH.max.z)),
             "stripped_dark_oak_log[axis=z]")

    roof = gable_roof(b, SH, ROOF, pitch=1, overhang=1, ends=WALL)
    roof_trim(b, roof, TRIM, fascia=False)

    # A log store leaning on the east wall, stacked with split spruce.
    lean_to(b, SH.face(Direction.EAST), LEAN_TO_ROOF, outward=Direction.EAST, depth=2,
            posts=FRAME, plate=False)
    for z in range(SH.min.z + 1, SH.max.z):
        for y in (1, 2):
            place(b, (20, y, z), "spruce_log[axis=x]")
    for x in (roof.min.x, roof.max.x):
        eave = Region.corners((x, roof.min.y, roof.min.z), (x, roof.min.y + 1, roof.max.z))
        weather(b, eave, ROOF, role=Role.ACCENT, chance=0.3, cluster=2, find=ROOF_SKIN, reshape=True)
