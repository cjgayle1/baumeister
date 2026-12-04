"""A stone watermill by a dry stream bed: wheel on the south wall, lean-to west, stack east."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    Role,
    RoofPlan,
    apron,
    beam,
    box,
    chimney,
    door,
    doorway,
    dormer,
    frame,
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
ROOF = STYLE.materials(Part.ROOF)
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

SHUTTER = "dark_oak_trapdoor"
LEAN_ROOF = MaterialSet.of(ROOF, secondary="dark_oak_slab")
STACK = MaterialSet.of(
    [("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
    secondary="cobbled_deepslate",
    trim="stone_brick_slab",
    accent="stone_bricks",
)
SURROUND = MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab")

# The mill: 11 east-west by 7 north-south, two storeys of five courses, knee wall to y8.
FOOT = Region.corners((0, 0, 0), (10, 0, 6))
SHELL = Region.corners((0, 1, 0), (10, 8, 6))
GROUND_ROOM = Region.corners((1, 1, 1), (9, 4, 5))
UPPER_DECK = Region.corners((1, 5, 1), (9, 5, 5))
UPPER_ROOM = Region.corners((1, 6, 1), (9, 8, 5))

DOOR_AT = (5, 1, 0)
DOOR_HOLE = Region.corners((5, 1, 0), (5, 2, 0))
DOOR_BAY = Region.corners((4, 1, 0), (6, 3, 0))
WEST_HOLE = Region.corners((0, 1, 3), (0, 2, 3))
WEST_BAY = Region.corners((0, 1, 2), (0, 3, 4))

FLIGHT = Region.corners((2, 1, 5), (6, 5, 5))  # up along the south wall, rising east

# The lucam: a timber-and-plaster sack hoist housing jutting from the north upper storey.
LUCAM_WALLS = Region.corners((4, 6, -3), (6, 9, 0))
LUCAM_ROOF = Region.corners((4, 6, -3), (6, 9, -1))
LUCAM_DECK = Region.corners((4, 5, -3), (6, 5, -1))
PLASTER = "calcite"

# The stream: a dry channel along the south wall, lined in the wall stone, no water.
# It runs past the plot at both ends and its far bank sits a course low, so the bed shows.
CHANNEL_X = (-4, 15)
CHANNEL = Region.corners((CHANNEL_X[0], -3, 8), (CHANNEL_X[1], 0, 11))
CHANNEL_BED = Region.corners((CHANNEL_X[0], -4, 8), (CHANNEL_X[1], -4, 11))
CHANNEL_MASS = Region.corners((CHANNEL_X[0], -5, 7), (CHANNEL_X[1], -1, 12))
# The stream's ground: earth either side of the stone lining, turf on both banks, so the bed
# reads as cut into the land rather than built on it.
STREAM_GROUND = Region.corners((CHANNEL_X[0], -5, 7), (CHANNEL_X[1], -1, 13))
NEAR_TURF = Region.corners((CHANNEL_X[0], 0, 7), (CHANNEL_X[1], 0, 7))
FAR_TURF = Region.corners((CHANNEL_X[0], 0, 13), (CHANNEL_X[1], 0, 13))
BED_MIX = [("gravel", 3), ("cobblestone", 1), ("mossy_cobblestone", 1)]

# An empty launder (the trough that would feed the wheel) on a trestle that doubles as the
# sluice frame at the head of the race.
SLUICE_X = -1
LAUNDER = Region.corners((SLUICE_X, 8, 8), (6, 8, 10))
FAR_COPING = Region.corners((CHANNEL_X[0], -1, 12), (CHANNEL_X[1], -1, 12))

# The wheel stands in the channel, in the x-y plane, centred east of the door line: a nine-wide
# ring in one plane, four spokes to the hub, eight paddles one cell beyond the ring. Paddles
# above grade are boarded three deep; the ones in the bed stay in the ring's plane, so no pocket
# between the banks reads as a room.
WHEEL_X, WHEEL_Y = 6, 2
WHEEL_Z = 9
RIM_Z = (8, 10)
RIM = sorted({(sx * x, sy * y) for x, y in [(0, 4), (1, 4), (1, 3), (2, 3), (3, 3), (3, 2), (3, 1), (4, 1), (4, 0)]
              for sx in (1, -1) for sy in (1, -1)})
SPOKES = [(sx * i, 0) for i in (1, 2, 3) for sx in (1, -1)] + \
         [(0, sy * i) for i in (1, 2, 3) for sy in (1, -1)]
PADDLES = [(0, 5), (0, -5), (5, 0), (-5, 0), (4, 3), (-4, 3), (4, -3), (-4, -3)]

ROOF_PLAN = RoofPlan.gable(SHELL)
STACK_REGION = Region.corners((9, 0, 2), (11, ROOF_PLAN.ridge_y + 3, 4))


def cell(x: int, y: int, z: int) -> Region:
    return Region.corners((x, y, z), (x, y, z))


def build_wheel(b: BuildContext) -> None:
    for dx, dy in RIM:
        box(b, cell(WHEEL_X + dx, WHEEL_Y + dy, WHEEL_Z), "spruce_planks")
    for dx, dy in SPOKES:
        axis = "x" if dy == 0 else "y"
        box(b, cell(WHEEL_X + dx, WHEEL_Y + dy, WHEEL_Z), f"stripped_dark_oak_log[axis={axis}]")
    for dx, dy in PADDLES:
        y = WHEEL_Y + dy
        low, high = RIM_Z if y >= 1 else (WHEEL_Z, WHEEL_Z)
        box(b, Region.corners((WHEEL_X + dx, y, low), (WHEEL_X + dx, y, high)),
            "dark_oak_slab[type=bottom]")
    # the axle, from the stones through the wall onto a pier standing in the bed
    box(b, Region.corners((WHEEL_X, -3, 11), (WHEEL_X, WHEEL_Y - 1, 11)), "stone_bricks")
    beam(b, Region.corners((WHEEL_X, WHEEL_Y, 4), (WHEEL_X, WHEEL_Y, 11)),
         "stripped_dark_oak_log[axis=z]")


def build(b: BuildContext) -> None:
    # ground first, the channel cut through it
    apron(b, FOOT, GROUND, margin=2, depth=5, path=Direction.NORTH, path_width=3)
    box(b, STREAM_GROUND, "dirt")
    box(b, NEAR_TURF, "grass_block")
    box(b, FAR_TURF, "grass_block")
    box(b, CHANNEL_MASS, WALL)
    box(b, CHANNEL, "air")
    box(b, CHANNEL_BED, BED_MIX)
    box(b, FAR_COPING, WALL, role=Role.TRIM)
    weather(b, FAR_COPING, WALL, role=Role.SECONDARY, chance=0.4, cluster=2)
    for at, plant in [((-3, 1, 13), "fern"), ((2, 1, 13), "short_grass"), ((9, 1, 13), "fern"),
                      ((13, 1, 13), "short_grass"), ((14, 1, 7), "fern")]:
        place(b, at, plant)

    # shell
    floor(b, FOOT, FLOOR)
    walls(b, SHELL, WALL)
    floor(b, UPPER_DECK, FLOOR, role=Role.SECONDARY)
    plinth(b, SHELL, PLINTH, courses=1, reserve=[DOOR_BAY, WEST_BAY])
    quoins(b, SHELL, WALL, role=Role.TRIM, reserve=[DOOR_BAY, WEST_BAY])

    # string course at the floor line, north and south
    beam(b, Region.corners((0, 4, -1), (10, 4, -1)), "stripped_dark_oak_log[axis=x]")
    beam(b, Region.corners((0, 4, 7), (10, 4, 7)), "stripped_dark_oak_log[axis=x]")

    # openings
    door(b, DOOR_AT, Direction.NORTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.NORTH, glazing=None)
    for x in (2, 8):
        framed_opening(b, Region.corners((x, 2, 0), (x, 3, 0)), FRAME, outward=Direction.NORTH,
                       shutters=SHUTTER)
    for x in (2, 8):
        framed_opening(b, Region.corners((x, 6, 0), (x, 7, 0)), FRAME, outward=Direction.NORTH,
                       shutters=SHUTTER)
    window_row(b, Region.corners((0, 6, 6), (10, 7, 6)), FRAME, outward=Direction.SOUTH,
               shutters=SHUTTER)
    framed_opening(b, Region.corners((0, 6, 3), (0, 7, 3)), FRAME, outward=Direction.WEST,
                   shutters=SHUTTER)
    doorway(b, WEST_HOLE, FRAME)
    door(b, WEST_HOLE.min, Direction.WEST, "spruce_door")

    # roof
    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends=WALL)
    roof_trim(b, roof, TRIM, fascia=False)
    for z in (-1, 7):
        weather(b, Region.corners((-1, 9, z), (11, 9, z)), ROOF, role=Role.ACCENT,
                chance=0.4, cluster=2, reshape=True)

    # the lucam over the door, on corbels, with a hoist beam under its gable
    floor(b, LUCAM_DECK, FLOOR, role=Role.SECONDARY)
    for x in (4, 6):
        box(b, Region.corners((x, 4, -3), (x, 4, -2)), "dark_oak_stairs[facing=south,half=top]")
    walls(b, LUCAM_WALLS, PLASTER)
    frame(b, LUCAM_WALLS, "dark_oak_log")
    box(b, Region.corners((5, 6, -2), (5, 9, -1)), "air")
    box(b, Region.corners((5, 6, 0), (5, 7, 0)), "air")
    framed_opening(b, Region.corners((5, 7, -3), (5, 8, -3)), FRAME, outward=Direction.NORTH,
                   shutters=SHUTTER)
    lucam_roof = gable_roof(b, LUCAM_ROOF, ROOF, pitch=1, overhang=1, ridge=Ridge.NORTH_SOUTH,
                            ends=PLASTER)
    roof_trim(b, lucam_roof, TRIM, fascia=False)
    beam(b, Region.corners((5, 11, -5), (5, 11, -4)), "stripped_dark_oak_log[axis=z]")
    place(b, (5, 10, -5), "iron_chain")

    # a stone dormer on the south slope, east of the lucam's line
    dormer(b, Region.corners((7, 10, 7), (9, 11, 7)), ROOF, outward=Direction.SOUTH,
           walls=WALL)

    # lean-to cart store on the west gable
    lean_to(b, Region.corners((0, 1, 1), (0, 4, 5)), LEAN_ROOF, outward=Direction.WEST,
            depth=2, posts="dark_oak_log", ends=WALL)
    floor(b, Region.corners((-2, 0, 2), (-1, 0, 4)), FLOOR, role=Role.ACCENT)
    place(b, (-2, 1, 2), "hay_block")
    place(b, (-2, 1, 4), "barrel")
    light(b, (-1, 1, 4), "lantern")

    # stack on the east gable with a fire into the mill room
    stack = chimney(b, STACK_REGION, STACK, batter=1, firebox=Direction.WEST, hearth=1)
    # take the drip ring off, leaving a plain shaft with a stone-brick pot
    drip_y = STACK_REGION.max.y - 2
    walls(b, Region.corners((STACK_REGION.min.x - 1, drip_y, STACK_REGION.min.z - 1),
                            (STACK_REGION.max.x + 1, drip_y, STACK_REGION.max.z + 1)), "air")
    hearth(b, Region.corners((9, 1, 2), (9, 2, 4)), SURROUND, outward=Direction.WEST)
    # a sloped foot on the stack's east face, standing proud of the plinth drip
    box(b, Region.corners((12, 1, 2), (12, 1, 4)), STACK)
    box(b, Region.corners((12, 2, 2), (12, 2, 4)), "stone_brick_stairs[facing=west]")

    # ageing: damp at the foot, cracks in the joints
    weather(b, Region.corners((-1, 1, -1), (11, 2, 7)), WALL, role=Role.SECONDARY,
            chance=0.35, cluster=2, find=list(WALL.blocks(Role.PRIMARY)))
    weather(b, SHELL, WALL, role=Role.ACCENT, chance=0.05, cluster=1,
            find=list(WALL.blocks(Role.PRIMARY)))


    # damp ground at the north wall foot, a few plants
    weather(b, Region.corners((-2, 0, -2), (12, 0, -1)), GROUND, role=Role.ACCENT,
            chance=0.3, cluster=2, find="grass_block")
    for at, plant in [((-2, 1, -2), "fern"), ((1, 1, -2), "short_grass"),
                      ((9, 1, -2), "poppy"), ((12, 1, 0), "short_grass"),
                      ((12, 1, 6), "fern"), ((-2, 1, 7), "dandelion")]:
        place(b, at, plant)

    # launder and sluice at the head of the race
    for z in (7, 12):
        box(b, Region.corners((SLUICE_X, -4, z), (SLUICE_X, 8, z)), "dark_oak_log")
    beam(b, Region.corners((SLUICE_X, 1, 7), (SLUICE_X, 1, 12)), "stripped_dark_oak_log[axis=z]")
    box(b, Region.corners((SLUICE_X, -3, 8), (SLUICE_X, -2, 11)), "spruce_planks")
    floor(b, LAUNDER, "spruce_slab[type=top]")
    for z in (8, 10):
        beam(b, Region.corners((SLUICE_X, 9, z), (6, 9, z)), "spruce_slab")

    # footbridge over the channel west of the wheel
    box(b, Region.corners((0, 0, 8), (1, 0, 10)), "spruce_planks")

    # ground floor: the mill room
    stairwell(b, FLIGHT, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence")
    build_wheel(b)
    place(b, (6, 2, 3), "grindstone[face=wall]", facing=Direction.NORTH)
    place(b, (6, 1, 3), "stonecutter")
    place(b, (7, 1, 3), "barrel")
    place(b, (5, 1, 3), "barrel")
    place(b, (1, 1, 1), "hay_block")
    place(b, (1, 1, 2), "hay_block")
    place(b, (1, 2, 1), "hay_block")

    furnish(b, Region.corners((7, 1, 1), (9, 1, 1)), "barrel",
            cluster=Cluster.COUNTER, facing=Direction.SOUTH)
    light_rhythm(b, GROUND_ROOM, "lantern[hanging=true]", pitch=4)

    # upper floor: the miller's loft
    furnish(b, Region.corners((1, 6, 1), (3, 6, 2)),
            MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
            cluster=Cluster.BED, facing=Direction.EAST)
    place(b, (8, 6, 1), "lectern", facing=Direction.SOUTH)
    place(b, (9, 6, 5), "barrel")
    place(b, (8, 6, 5), "barrel")
    light_rhythm(b, UPPER_ROOM, "wall_torch", pitch=4)
