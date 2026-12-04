"""A stone watchtower: a spiral stair round a newel, a bunk room, and a jettied timber lookout."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Role,
    RoofPlan,
    apron,
    beam,
    box,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    hip_roof,
    lean_to,
    light,
    pillar,
    place,
    plinth,
    quoins,
    replace,
    roof_trim,
    stair_run,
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
# The skin in spruce alone; the table's dark oak goes on as one eave course.
SKIN = MaterialSet.of(ROOF.blocks()[0], secondary=ROOF.blocks(Role.SECONDARY), trim=ROOF.blocks(Role.TRIM))
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)
STEPS = MaterialSet.of("spruce_stairs", secondary="spruce_planks")

# The shaft: 9x9 stone, walls to y17. Interior 1..7, newel 3..5.
SHAFT = Region.corners((0, 0, 0), (8, 17, 8))
INSIDE = SHAFT.inset(1, y=0)
NEWEL = Region.corners((3, 1, 3), (5, 17, 5))
GROUND_DECK = Region.corners((1, 0, 1), (7, 0, 7))
MID_DECK = Region.corners((1, 12, 1), (7, 12, 7))

# The lookout: jettied one cell out on every side.
LOOK = Region.corners((-1, 18, -1), (9, 22, 9))
LOOK_DECK = LOOK.face(Direction.DOWN)
CORBELS = Region.corners((-1, 17, -1), (9, 17, 9))
PLATE = LOOK.face(Direction.UP)
RAIL = Region.corners((0, 19, 0), (8, 19, 8))

# The spiral: six flights of three, clockwise, a 2x2 landing at each corner.
FLIGHTS = [
    (Region.corners((3, 1, 1), (5, 3, 2)), Direction.EAST),
    (Region.corners((6, 4, 3), (7, 6, 5)), Direction.SOUTH),
    (Region.corners((3, 7, 6), (5, 9, 7)), Direction.WEST),
    (Region.corners((1, 10, 3), (1, 12, 5)), Direction.NORTH),
    (Region.corners((3, 13, 1), (5, 15, 2)), Direction.EAST),
    (Region.corners((6, 16, 3), (7, 18, 5)), Direction.SOUTH),
]
LANDINGS = [
    Region.corners((6, 3, 1), (7, 3, 2)),
    Region.corners((6, 6, 6), (7, 6, 7)),
    Region.corners((1, 9, 6), (2, 9, 7)),
    Region.corners((6, 15, 1), (7, 15, 2)),
]

DOOR_AT = (4, 1, 8)
DOOR_HOLE = Region.corners((4, 1, 8), (4, 2, 8))
DOOR_BAY = Region.corners((3, 0, 8), (5, 3, 8))

# Arrow slits following the stair, one 1x2 hole each: (face, x or z along it, bottom y).
SLITS = [
    (Direction.NORTH, 4, 3),
    (Direction.NORTH, 4, 9),
    (Direction.NORTH, 4, 14),
    (Direction.EAST, 4, 7),
    (Direction.EAST, 4, 13),
    (Direction.SOUTH, 4, 9),
    (Direction.SOUTH, 4, 14),
    (Direction.WEST, 4, 6),
    (Direction.WEST, 4, 12),
]

LEAN_FACE = Region.corners((8, 0, 1), (8, 5, 7))


def slit(direction: Direction, along: int, y: int) -> Region:
    if direction is Direction.NORTH:
        return Region.corners((along, y, 0), (along, y + 1, 0))
    if direction is Direction.SOUTH:
        return Region.corners((along, y, 8), (along, y + 1, 8))
    if direction is Direction.EAST:
        return Region.corners((8, y, along), (8, y + 1, along))
    return Region.corners((0, y, along), (0, y + 1, along))


def corbel_row(b: BuildContext, side: Region, facing: Direction) -> None:
    """Brackets on every other cell of one side of the corbel course."""
    for cell in side.cells():
        if (cell.x + cell.z) % 2 == 0:
            place(b, cell, f"dark_oak_stairs[facing={facing},half=top]")


def build(b: BuildContext) -> None:
    apron(b, SHAFT, GROUND, margin=3, path=Direction.SOUTH, reserve=DOOR_BAY)

    # Shaft, decks and newel.
    walls(b, SHAFT, WALL)
    floor(b, GROUND_DECK, FLOOR)
    floor(b, MID_DECK, FLOOR, role=Role.SECONDARY)

    # Corbel course and the jettied lookout deck.
    for side, facing in (
        (CORBELS.face(Direction.NORTH), Direction.SOUTH),
        (CORBELS.face(Direction.SOUTH), Direction.NORTH),
    ):
        corbel_row(b, side, facing)
    for side, facing in (
        (CORBELS.face(Direction.WEST).inset(1, x=0, y=0), Direction.EAST),
        (CORBELS.face(Direction.EAST).inset(1, x=0, y=0), Direction.WEST),
    ):
        corbel_row(b, side, facing)
    floor(b, LOOK_DECK, FLOOR, role=Role.SECONDARY)

    box(b, NEWEL, WALL)

    # The spiral stair.
    for landing in LANDINGS:
        box(b, landing, "spruce_planks")
    for i, (flight, facing) in enumerate(FLIGHTS):
        if flight.max.y == 12:
            # One lane wide, so the bunk room is reached past the well along the inner lane.
            stairwell(b, flight, STEPS, facing=facing)
        elif flight.max.y == 18:
            stairwell(b, flight, STEPS, facing=facing, railing=TRIM.blocks(Role.ACCENT)[0])
        else:
            stair_run(b, flight, STEPS, facing=facing)

    # Depth on the shaft: pilaster bands, plinth, quoins.
    for direction in (Direction.NORTH, Direction.SOUTH, Direction.WEST):
        face = SHAFT.face(direction)
        band = Region.corners((face.min.x, 3, face.min.z), (face.max.x, 16, face.max.z))
        wall_relief(b, band, WALL, outward=direction, pitch=6)
    east = SHAFT.face(Direction.EAST)
    wall_relief(
        b,
        Region.corners((east.min.x, 7, east.min.z), (east.max.x, 16, east.max.z)),
        WALL,
        outward=Direction.EAST,
        pitch=6,
    )
    plinth(b, SHAFT, PLINTH, courses=2, reserve=DOOR_BAY)
    # Buttress feet: the bands step out a second cell over the plinth.
    for direction in (Direction.NORTH, Direction.SOUTH, Direction.WEST):
        face = SHAFT.face(direction)
        foot = Region.corners((face.min.x, 1, face.min.z), (face.max.x, 2, face.max.z))
        wall_relief(b, foot, PLINTH, outward=direction, pitch=6, outset=2)
    quoins(b, SHAFT, WALL, role=Role.TRIM, reserve=DOOR_BAY)

    # Openings.
    for direction, along, y in SLITS:
        framed_opening(b, slit(direction, along, y), FRAME, outward=direction)
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None)
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")

    # Lean-to woodstore on the east foot.
    lean_to(
        b,
        LEAN_FACE,
        MaterialSet.of("spruce_stairs", secondary="spruce_slab"),
        outward=Direction.EAST,
        depth=3,
        posts=FRAME,
        plate=False,
        ends=WALL,
    )
    # A log pile in the woodstore.
    beam(b, Region.corners((9, 0, 2), (10, 0, 2)), FLOOR, role=Role.TRIM)
    beam(b, Region.corners((9, 0, 6), (10, 0, 6)), FLOOR, role=Role.TRIM)

    # The lookout gallery: posts, rail, plate.
    for x in (-1, 4, 9):
        for z in (-1, 4, 9):
            if x == 4 and z == 4:
                continue
            pillar(b, Region.corners((x, 19, z), (x, 21, z)), FRAME)
    walls(b, PLATE, FRAME, role=Role.TRIM)
    walls(b, RAIL, TRIM, role=Role.ACCENT)

    roof = hip_roof(b, LOOK, SKIN, pitch=1, overhang=1)
    # Boarding under the skin, one stepped ring per course, so each course bears on the one below.
    for j in range(6):
        ring = Region.corners((LOOK.min.x + j, LOOK.max.y + 1 + j, LOOK.min.z + j),
                              (LOOK.max.x - j, LOOK.max.y + 1 + j, LOOK.max.z - j))
        walls(b, ring, ROOF, role=Role.SECONDARY)
    replace(b, Region.corners((roof.min.x, roof.min.y, roof.min.z), (roof.max.x, roof.min.y, roof.max.z)),
            "spruce_stairs", "dark_oak_stairs")
    # One small gablet on the south slope, over the door and the approach.
    y = RoofPlan.hip(LOOK).skin_y(4, 8) + 1
    dormer(b, Region.corners((3, y, 8), (5, y + 1, 8)), SKIN, outward=Direction.SOUTH, walls=FRAME, overhang=0)
    roof_trim(b, roof, TRIM)

    # Clean dressed stone above the first storey; the moss stays low.
    upper = Region.corners((-2, 8, -2), (10, 17, 10))
    replace(b, upper, "mossy_stone_bricks", "stone_bricks")
    replace(b, upper, "mossy_cobblestone", ["cobblestone", "andesite"])

    # Weathering low on the walls, where damp sits.
    low = Region.corners((-2, 0, -2), (10, 3, 10))
    weather(b, low, WALL, chance=0.35, cluster=2, find=list(WALL.blocks()), role=Role.SECONDARY)

    # Ground room: fletcher's counter under the east flight, lanterns.
    furnish(
        b,
        Region.corners((7, 1, 3), (7, 2, 5)),
        MaterialSet.of([("barrel", 2), ("fletching_table", 1)]),
        cluster=Cluster.COUNTER,
        facing=Direction.WEST,
    )
    light(b, (6, 1, 7), "lantern")
    light(b, (4, 11, 6), "lantern[hanging=true]")
    light(b, (1, 1, 1), "lantern")

    # A lantern on the outer corner of every landing, marking each turn of the spiral.
    for x, y, z in ((7, 4, 1), (7, 7, 7), (1, 10, 7), (7, 16, 1)):
        light(b, (x, y, z), "lantern")

    # Torches on the newel along the climb.
    light(b, (4, 5, 2), "wall_torch", facing=Direction.NORTH)
    light(b, (6, 8, 4), "wall_torch", facing=Direction.EAST)
    light(b, (4, 11, 7), "wall_torch", facing=Direction.NORTH)
    light(b, (4, 17, 2), "wall_torch", facing=Direction.NORTH)

    # The low pocket under the upper north-east landing is a store cupboard.
    for x, z in ((6, 1), (7, 1), (6, 2), (7, 2), (7, 3)):
        place(b, (x, 13, z), "barrel[facing=up]")

    # Bunk room.
    furnish(b, Region.corners((6, 13, 6), (7, 13, 7)), "red_bed", cluster=Cluster.BED, facing=Direction.WEST)
    furnish(
        b,
        Region.corners((2, 13, 7), (4, 14, 7)),
        MaterialSet.of([("barrel", 2), ("crafting_table", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER,
        facing=Direction.NORTH,
    )
    light(b, (3, 17, 6), "lantern[hanging=true]")
    light(b, (1, 17, 1), "lantern[hanging=true]")
    light(b, (7, 15, 4), "lantern[hanging=true]")

    # Lookout: the signal bell and lanterns on the rail corners.
    place(b, (4, 19, 4), "bell")
    for x, z in ((0, 0), (8, 0), (0, 8), (8, 8)):
        light(b, (x, 20, z), "lantern")
    light(b, (2, 19, 2), "lantern")
    light(b, (6, 19, 6), "lantern")
