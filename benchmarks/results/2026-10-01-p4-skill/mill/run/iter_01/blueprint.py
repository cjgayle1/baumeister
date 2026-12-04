"""A watermill by a dry stream bed: stone milling floor, plastered timber loft, wheel on the east gable."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    Role,
    apron,
    beam,
    box,
    chimney,
    door,
    hearth,
    interior_wall,
    light,
    floor,
    frame,
    framed_opening,
    furnish,
    gable_roof,
    lean_to,
    light_rhythm,
    pillar,
    place,
    quoins,
    roof_trim,
    stairwell,
    wall_relief,
    walls,
    weather,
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
PLASTER = "calcite"
WHEEL = "spruce_planks"
# The stack in the wall table's cleaner stones; damp is weathered onto its foot only.
STACK = MaterialSet.of(
    [("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
    secondary=WALL.blocks(Role.SECONDARY)[0], trim="stone_bricks", accent="stone_bricks",
)
DRIP = STYLE.materials(Part.PLINTH).blocks(Role.TRIM)[0]
CORBEL = "dark_oak_stairs[half=top]"

# The mill: 13 east-west by 9 north-south.
DECK = Region.corners((0, 0, 0), (12, 0, 8))
LOWER = Region.corners((0, 1, 0), (12, 4, 8))
FLOOR_LINE = Region.corners((0, 5, 0), (12, 5, 8))
UPPER_DECK = Region.corners((1, 5, 1), (11, 5, 7))
UPPER = Region.corners((0, 6, 0), (12, 9, 8))
LOWER_ROOM = LOWER.inset(1, y=0)
UPPER_ROOM = UPPER.inset(1, y=0)

FRONT_DOOR = (6, 1, 8)
FRONT_BAY = Region.corners((5, 1, 8), (7, 3, 8))
WEST_DOOR = (0, 1, 4)
WEST_BAY = Region.corners((0, 1, 3), (0, 3, 5))

BAY = Region.corners((4, 6, 8), (8, 9, 10))
BAY_BEAM = Region.corners((4, 5, 8), (8, 5, 10))
CHIMNEY = Region.corners((4, 0, -2), (6, 18, 0))
FIREPLACE = Region.corners((4, 1, 0), (6, 2, 0))
HEARTH = MaterialSet.of(FRAME.blocks()[0], secondary=PLINTH.blocks()[0], trim=TRIM.blocks(Role.TRIM)[0])

STAIR = Region.corners((7, 1, 7), (11, 5, 7))
PARTITION = Region.corners((4, 6, 1), (4, 9, 7))

# The stream runs north-south past the east gable; its bed is laid dry.
STREAM_Z = (-3, 11)
CHANNEL = Region.corners((14, -2, STREAM_Z[0]), (17, 0, STREAM_Z[1]))
BED = Region.corners((14, -3, STREAM_Z[0]), (17, -3, STREAM_Z[1]))
NEAR_BANK = Region.corners((13, -3, STREAM_Z[0]), (13, -1, STREAM_Z[1]))
FAR_BANK = Region.corners((18, -3, STREAM_Z[0]), (19, -1, STREAM_Z[1]))
FAR_TURF = Region.corners((18, 0, STREAM_Z[0]), (19, 0, STREAM_Z[1]))
WEIR = Region.corners((14, -2, STREAM_Z[0]), (17, -2, STREAM_Z[0]))
BOULDERS = ((14, -1), (17, 2), (16, 9), (14, 7), (17, 10))
BANK_PLANTS = ((18, -2, "fern"), (19, 1, "short_grass"), (18, 6, "fern"), (19, 9, "short_grass"), (18, 11, "fern"), (13, -3, "fern"), (13, 11, "short_grass"))
BANK_TURF = Region.corners((13, 0, STREAM_Z[0]), (13, 0, STREAM_Z[1]))

# The wheel stands in the plane x = 15, hub at y 3, z 4, radius 4; its foot dips into the bed.
WX, WY, WZ = 15, 3, 4
AXLE = Region.corners((9, WY, WZ), (18, WY, WZ))
SPINDLE = Region.corners((10, 2, WZ), (10, 2, WZ))
# Rim offsets (dz, dy) from the hub, a stepped circle of radius 4.
RIM = (
    [(dz, 4) for dz in range(-2, 3)] + [(dz, -4) for dz in range(-2, 3)]
    + [(dz, dy) for dz in (-3, -2, 2, 3) for dy in (3, -3)]
    + [(dz, dy) for dz in (-4, -3, 3, 4) for dy in (2, -2)]
    + [(dz, dy) for dz in (-4, 4) for dy in (-1, 0, 1)]
)
BED_MIX = MaterialSet.of([("gravel", 3), ("coarse_dirt", 1)])


def build_wheel(b: BuildContext) -> None:
    for dz, dy in RIM:
        box(b, Region.corners((WX, WY + dy, WZ + dz), (WX, WY + dy, WZ + dz)), WHEEL)
    pillar(b, Region.corners((WX, WY - 3, WZ), (WX, WY + 3, WZ)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((WX, WY, WZ - 3), (WX, WY, WZ + 3)), FRAME, role=Role.TRIM)
    beam(b, AXLE, FRAME, role=Role.TRIM)
    pillar(b, Region.corners((18, 1, WZ), (18, WY - 1, WZ)), FRAME)
    box(b, SPINDLE, FRAME, role=Role.TRIM)
    for dz in (-1, 1):
        place(b, (WX, WY + 5, WZ + dz), "spruce_trapdoor[half=bottom]")
        place(b, (WX, WY - 5, WZ + dz), "spruce_trapdoor[half=top]")
    for dy in (-1, 1):
        place(b, (WX, WY + dy, WZ - 5), "spruce_trapdoor[open=true]", facing=Direction.SOUTH)
        place(b, (WX, WY + dy, WZ + 5), "spruce_trapdoor[open=true]", facing=Direction.NORTH)


def dress_gable(b: BuildContext, x: int, proud: int) -> None:
    """A tie beam at the eave, a king post standing proud to the ridge, two raking struts."""
    beam(b, Region.corners((x, 10, 0), (x, 10, 8)), FRAME)
    pillar(b, Region.corners((proud, 10, 4), (proud, 14, 4)), FRAME)
    for z, y in ((2, 11), (3, 12), (6, 11), (5, 12)):
        box(b, Region.corners((x, y, z), (x, y, z)), FRAME)


def build(b: BuildContext) -> None:
    # Ground first, then the dry channel cut through it.
    apron(b, DECK, GROUND, margin=2, path=Direction.SOUTH, reserve=FRONT_BAY)
    floor(b, DECK, FLOOR)

    # Massing: stone milling floor, timber floor line, plastered loft.
    walls(b, LOWER, WALL)
    walls(b, FLOOR_LINE, FRAME, role=Role.TRIM)
    floor(b, UPPER_DECK, FLOOR, role=Role.SECONDARY)
    walls(b, UPPER, PLASTER)
    frame(b, UPPER, FRAME)

    # Depth: quoins, a drip course on corbels where the stone meets the timber, a centre post
    # standing proud of the plaster on each long face.
    quoins(b, LOWER, WALL, role=Role.TRIM, reserve=[FRONT_BAY])
    walls(b, FLOOR_LINE.outset(1, y=0), DRIP)
    for x in (0, 4, 8, 12):
        place(b, (x, 4, -1), CORBEL, facing=Direction.SOUTH)
        place(b, (x, 4, 9), CORBEL, facing=Direction.NORTH)
    for side in (Direction.EAST, Direction.WEST):
        wall_relief(b, UPPER.face(side), FRAME, outward=side, outset=1, pitch=6)

    # Openings.
    door(b, FRONT_DOOR, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners((6, 1, 8), (6, 2, 8)), FRAME, outward=Direction.SOUTH, glazing=None)
    door(b, WEST_DOOR, Direction.WEST, "spruce_door")
    framed_opening(b, Region.corners((0, 1, 4), (0, 2, 4)), FRAME, outward=Direction.WEST, glazing=None, sill=False)
    shutters = FRAME.blocks(Role.ACCENT)[0]
    for x in (3, 9):
        framed_opening(b, Region.corners((x, 2, 8), (x, 3, 8)), FRAME, outward=Direction.SOUTH, shutters=shutters)
    for x in (2, 9):
        framed_opening(b, Region.corners((x, 2, 0), (x, 3, 0)), FRAME, outward=Direction.NORTH, shutters=shutters)
        framed_opening(b, Region.corners((x, 7, 0), (x, 8, 0)), FRAME, outward=Direction.NORTH, shutters=shutters)
    for x in (2, 10):
        framed_opening(b, Region.corners((x, 7, 8), (x, 8, 8)), FRAME, outward=Direction.SOUTH, shutters=shutters)
    framed_opening(b, Region.corners((12, 7, 4), (12, 8, 4)), FRAME, outward=Direction.EAST, shutters=shutters)
    framed_opening(b, Region.corners((0, 7, 4), (0, 8, 4)), FRAME, outward=Direction.WEST, shutters=shutters)

    # Roof.
    roof = gable_roof(b, UPPER, ROOF, pitch=1, overhang=1, ends=PLASTER)
    roof_trim(b, roof, TRIM, fascia=False)
    dress_gable(b, 0, -1)
    dress_gable(b, 12, 13)

    # The hoist bay over the front door, jettied out on two posts, with its own gable.
    walls(b, BAY_BEAM, FRAME, role=Role.TRIM)
    floor(b, Region.corners((5, 5, 9), (7, 5, 9)), FLOOR, role=Role.SECONDARY)
    for x in (4, 8):
        pillar(b, Region.corners((x, 1, 10), (x, 4, 10)), FRAME)
    walls(b, BAY, PLASTER)
    frame(b, BAY, FRAME)
    box(b, Region.corners((5, 6, 8), (7, 9, 9)), "air")
    framed_opening(b, Region.corners((6, 7, 10), (6, 8, 10)), FRAME, outward=Direction.SOUTH, shutters=shutters)
    bay_roof = gable_roof(b, BAY, ROOF, ridge=Ridge.NORTH_SOUTH, ends=PLASTER)
    roof_trim(b, bay_roof, TRIM, fascia=False)

    # A stack against the north wall, through the middle of the slope.
    chimney(b, CHIMNEY, STACK, batter=2, firebox=Direction.SOUTH, hearth=1)
    hearth(b, FIREPLACE, HEARTH, outward=Direction.SOUTH)

    # Lean-to store on the west gable.
    lean_to(b, Region.corners((0, 1, 2), (0, 4, 6)), MaterialSet.of(ROOF, secondary=ROOF.blocks(Role.TRIM)[0]), outward=Direction.WEST, depth=3,
            posts=FRAME, plate=True)
    floor(b, Region.corners((-3, 0, 2), (-1, 0, 6)), FLOOR, role=Role.ACCENT)

    # Interior, milling floor.
    stairwell(b, STAIR, "spruce_stairs", facing=Direction.WEST, railing=TRIM.blocks(Role.ACCENT)[0])
    place(b, (10, 1, 4), "grindstone[face=floor]", facing=Direction.WEST)
    place(b, (9, 1, 4), "stonecutter")
    furnish(b, Region.corners((1, 1, 7), (4, 2, 7)), MaterialSet.of([("barrel", 3), ("composter", 1)], secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.NORTH)
    place(b, (1, 1, 5), "hay_block")
    place(b, (1, 2, 5), "hay_block")
    place(b, (1, 1, 6), "hay_block")
    light_rhythm(b, LOWER_ROOM, "lantern[hanging=true]", pitch=4)

    # Interior, miller's loft.
    furnish(b, Region.corners((1, 6, 6), (3, 6, 7)), MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
            cluster=Cluster.BED, facing=Direction.EAST)
    furnish(b, Region.corners((5, 6, 4), (6, 7, 6)), MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.SOUTH)
    furnish(b, Region.corners((11, 6, 2), (11, 7, 6)), MaterialSet.of("barrel", secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    interior_wall(b, PARTITION, FRAME, role=Role.TRIM)
    door(b, (4, 6, 3), Direction.WEST, "spruce_door")
    light_rhythm(b, UPPER_ROOM, "wall_torch", pitch=4)
    light(b, (1, 8, 2), "wall_torch", facing=Direction.EAST)

    # The dry stream bed, banks and wheel.
    box(b, CHANNEL, "air")
    floor(b, BED, BED_MIX)
    box(b, NEAR_BANK, WALL, role=Role.SECONDARY)
    box(b, FAR_BANK, WALL, role=Role.SECONDARY)
    floor(b, BANK_TURF, GROUND)
    floor(b, FAR_TURF, GROUND)
    beam(b, WEIR, WALL, role=Role.SECONDARY)
    for x, z in BOULDERS:
        place(b, (x, -2, z), WALL.blocks(Role.SECONDARY)[0])
    build_wheel(b)

    # Weathering: damp at the wall foot, moss at the eaves.
    weather(b, Region.corners((0, 1, 0), (12, 2, 8)), WALL, role=Role.SECONDARY, chance=0.35, cluster=2,
            find=list(WALL.blocks()))
    weather(b, LOWER, WALL, role=Role.ACCENT, chance=0.05, cluster=0, find=list(WALL.blocks()))
    eave_n = Region.corners((roof.min.x, roof.min.y, roof.min.z), (roof.max.x, roof.min.y + 1, roof.min.z + 1))
    eave_s = Region.corners((roof.min.x, roof.min.y, roof.max.z - 1), (roof.max.x, roof.min.y + 1, roof.max.z))
    for eave in (eave_n, eave_s):
        weather(b, eave, ROOF, role=Role.ACCENT, chance=0.3, cluster=2, reshape=True, find=list(ROOF.blocks()))
    weather(b, Region.corners((CHIMNEY.min.x - 2, 0, CHIMNEY.min.z - 2), (CHIMNEY.max.x + 2, 3, CHIMNEY.max.z)),
            WALL, role=Role.SECONDARY, chance=0.4, cluster=2, find=list(STACK.blocks()))
    weather(b, DECK.outset(1, y=0), GROUND, role=Role.ACCENT, chance=0.6, cluster=2, find="grass_block")
    weather(b, Region.corners((13, 0, STREAM_Z[0]), (19, 0, STREAM_Z[1])), GROUND, role=Role.ACCENT, chance=0.4,
            cluster=2, find="grass_block")
    for x, z, plant in BANK_PLANTS:
        place(b, (x, 1, z), plant)
