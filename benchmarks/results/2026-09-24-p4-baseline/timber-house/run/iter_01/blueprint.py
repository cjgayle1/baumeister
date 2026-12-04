"""A two-storey timber-framed house with an attic: stone hall, jettied framed upper, gabled roof."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    Role,
    apron,
    beam,
    box,
    chimney,
    dormer,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    interior_wall,
    lean_to,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    stairwell,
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
# Plaster infill between the frame, as prose.never allows in a timber upper storey and gable.
INFILL = "calcite"
# The stack: the wall table's primary without its mossy share, which the weathering puts at the
# foot; a dark slab drip rather than a dressed-stone collar.
STACK_STONE = MaterialSet.of(
    [("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
    secondary=WALL.blocks(Role.SECONDARY)[0], trim="cobbled_deepslate_slab",
    accent=WALL.blocks(Role.ACCENT)[0],
)
# Boards for the dormer faces and cheeks, from the roof table's secondary.
BOARDS = MaterialSet.of([("spruce_planks", 3), ("dark_oak_planks", 1)])
LEAN = MaterialSet.of(ROOF.blocks(Role.PRIMARY), secondary="dark_oak_slab")

# Regions, in blueprint space. x east, y up, z south.
SITE = Region.corners((-3, 0, 0), (17, 0, 8))  # footprint the apron rings: shed to stack
DECK0 = Region.corners((0, 0, 0), (14, 0, 8))
HALL = Region.corners((0, 1, 0), (14, 4, 8))  # stone ground storey
HALL_IN = HALL.inset(1, y=0)
SHED_FLOOR = Region.corners((-3, 0, 0), (-1, 0, 8))
DECK1 = Region.corners((0, 5, -1), (14, 5, 9))  # jettied one cell north and south
UPPER = Region.corners((0, 6, -1), (14, 11, 9))  # framed storey plus knee wall
DECK2 = Region.corners((1, 10, 0), (13, 10, 8))  # attic floor
GIRT = Region.corners((0, 10, -1), (14, 10, 9))  # girding beam ring at the attic floor line
PLAN = RoofPlan.gable(UPPER)

DOOR = Region.corners((7, 1, 8), (7, 2, 8))
DOOR_BAY = DOOR.outset(1, y=0, z=0)
STACK = Region.corners((14, 0, 3), (16, PLAN.ridge_y + 3, 5))
BREAST = Region.corners((15, 0, 2), (17, 4, 6))  # hall-height breast the stack steps back from
# (x range, face z, knee-wall z, facing): one dormer centred on each slope, each on a post.
DORMERS = (((6, 8), -2, -1, Direction.NORTH), ((6, 8), 10, 9, Direction.SOUTH))


def build(b: BuildContext) -> None:
    # Ground.
    floor(b, SITE, GROUND)
    apron(b, SITE, GROUND, margin=2, path=Direction.SOUTH, path_width=3)
    floor(b, DECK0, FLOOR)
    floor(b, SHED_FLOOR, FLOOR, role=Role.ACCENT)

    # Stone hall.
    walls(b, HALL, WALL)
    quoins(b, HALL, WALL, role=Role.TRIM)
    # Windows lifted clear of the plinth, heads tucked under the jetty beam.
    for x in (3, 11):
        framed_opening(b, Region.corners((x, 3, 0), (x, 4, 0)), FRAME, outward=Direction.NORTH,
                       shutters=FRAME.blocks(Role.ACCENT)[0])
    for x in (3, 11):
        framed_opening(b, Region.corners((x, 3, 8), (x, 4, 8)), FRAME, outward=Direction.SOUTH,
                       shutters=FRAME.blocks(Role.ACCENT)[0])
    plinth(b, HALL, PLINTH, courses=1, reserve=DOOR_BAY)
    # A buttress against the middle of the north wall, capped with the plinth's drip.
    pillar(b, Region.corners((7, 1, -2), (7, 2, -2)), PLINTH)
    beam(b, Region.corners((7, 3, -2), (7, 3, -2)), PLINTH, role=Role.TRIM)
    framed_opening(b, DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    door(b, DOOR.min, Direction.SOUTH, "spruce_door")
    # The entry: a proud lintel over the door and a lantern either side under the jetty.
    beam(b, Region.corners((6, 3, 9), (8, 3, 9)), FRAME, role=Role.TRIM)

    # Jetty: deck, bressummer rim, corbels under it.
    floor(b, DECK1, FLOOR, role=Role.SECONDARY)
    walls(b, DECK1, FRAME, role=Role.TRIM)
    for x in (0, 7, 14):
        for z in (-1, 9):
            beam(b, Region.corners((x, 4, z), (x, 4, z)), FRAME, role=Role.TRIM)
    for x in (6, 8):
        light(b, (x, 4, 9), "lantern[hanging=true]")

    # Framed upper storey: plaster infill, corner and middle posts, girding beam.
    walls(b, UPPER, INFILL)
    for c in UPPER.corners_at():
        pillar(b, c, FRAME)
    for z in (-1, 9):
        pillar(b, Region.corners((7, 6, z), (7, 11, z)), FRAME)
    walls(b, GIRT, FRAME, role=Role.TRIM)
    floor(b, DECK2, FLOOR, role=Role.SECONDARY)
    # Posts standing proud of the jetty faces, so the long elevations are not flat.
    for x in (-1, 15):
        for z in (1, 7):
            pillar(b, Region.corners((x, 6, z), (x, 11, z)), FRAME)
    for x in (3, 11):
        framed_opening(b, Region.corners((x, 7, -1), (x, 8, -1)), FRAME, outward=Direction.NORTH,
                       shutters=FRAME.blocks(Role.ACCENT)[0])
    for x in (3, 11):
        framed_opening(b, Region.corners((x, 7, 9), (x, 8, 9)), FRAME, outward=Direction.SOUTH)
    framed_opening(b, Region.corners((0, 7, 4), (0, 8, 4)), FRAME, outward=Direction.WEST,
                   shutters=FRAME.blocks(Role.ACCENT)[0])

    # Roof.
    roof = gable_roof(b, UPPER, ROOF, pitch=1, overhang=1, ends=INFILL)
    framed_opening(b, Region.corners((0, 13, 4), (0, 14, 4)), FRAME, outward=Direction.WEST,
                   shutters=FRAME.blocks(Role.ACCENT)[0])
    # Gable studs, and a collar beam over the west attic window.
    for x in (0, 14):
        for z in (1, 7):
            pillar(b, Region.corners((x, 12, z), (x, 14, z)), FRAME)
    beam(b, Region.corners((0, 15, 2), (0, 15, 6)), FRAME, role=Role.TRIM)
    roof_trim(b, roof, TRIM, fascia=False)
    # Each dormer is jettied over the eave: the eave is cut back under it, the knee wall
    # carried up behind, and a proud post runs up the jetty face to carry the dormer's face.
    for (x0, x1), zf, zw, out in DORMERS:
        y0 = PLAN.skin_y(x0, zf) + 1
        dormer(b, Region.corners((x0, y0, zf), (x1, y0 + 1, zf)), ROOF, outward=out,
               walls=BOARDS, overhang=0)
        for x in (x0, x1):
            box(b, Region.corners((x, 12, zf), (x, 12, zf)), "air")
        box(b, Region.corners((x0, 12, zw), (x1, 12, zw)), INFILL)
        pillar(b, Region.corners((x0 + 1, 6, zf), (x0 + 1, 12, zf)), FRAME)
    # Stepped stack: a broad breast to the jetty line, a drip shoulder, then the shaft.
    box(b, BREAST, STACK_STONE)
    box(b, BREAST.face(Direction.UP).moved(y=1), STACK_STONE, role=Role.TRIM)
    chimney(b, STACK, STACK_STONE, batter=1, firebox=Direction.WEST, hearth=1)
    lean_to(b, HALL.face(Direction.WEST).inset(1, x=0, y=0), LEAN, outward=Direction.WEST, depth=3,
            posts=FRAME, plate=False, ends=PLINTH)
    # Cordwood stacked under the woodshed, behind a stone kerb between its posts.
    box(b, Region.corners((-2, 1, 2), (-1, 3, 6)), "spruce_log[axis=z]")
    box(b, Region.corners((-3, 1, 2), (-3, 1, 6)), PLINTH)

    # Hall interior.
    stairwell(b, Region.corners((7, 1, 1), (11, 5, 1)), "spruce_stairs", facing=Direction.EAST,
              railing=TRIM.blocks(Role.ACCENT)[0])
    furnish(b, Region.corners((10, 1, 4), (11, 2, 6)), MaterialSet.of(
        "spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.SOUTH)
    furnish(b, Region.corners((1, 1, 2), (1, 2, 6)), MaterialSet.of(
        [("barrel", 2), ("crafting_table", 1), ("furnace", 1)], secondary="dark_oak_slab"),
        cluster=Cluster.COUNTER, facing=Direction.EAST)
    light_rhythm(b, HALL_IN, pitch=4)

    # Upper chambers.
    interior_wall(b, Region.corners((8, 6, 0), (8, 9, 8)), FLOOR, role=Role.SECONDARY)
    doorway(b, Region.corners((8, 6, 3), (8, 7, 3)), FRAME)
    stairwell(b, Region.corners((7, 6, 4), (7, 10, 8)), "spruce_stairs", facing=Direction.NORTH,
              railing=TRIM.blocks(Role.ACCENT)[0])
    bed = MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet")
    furnish(b, Region.corners((1, 6, 7), (3, 6, 8)), bed, cluster=Cluster.BED,
            facing=Direction.EAST)
    furnish(b, Region.corners((11, 6, 7), (13, 6, 8)), bed, cluster=Cluster.BED,
            facing=Direction.WEST)
    light_rhythm(b, Region.corners((1, 6, 0), (7, 9, 8)), pitch=4)
    light_rhythm(b, Region.corners((9, 6, 0), (13, 9, 8)), pitch=4)

    # Attic loft.
    furnish(b, Region.corners((11, 11, 3), (13, 11, 4)), bed, cluster=Cluster.BED,
            facing=Direction.WEST)
    for z in (2, 6):
        place(b, (1, 11, z), "barrel")
    light(b, (4, 11, 6), "lantern")
    light(b, (10, 11, 6), "lantern")

    # Weathering where water sits.
    weather(b, Region.corners((0, 1, 0), (17, 2, 8)), WALL, chance=0.35, cluster=2,
            find=list(WALL.blocks()), role=Role.SECONDARY)
    # Moss along the eave course only, grown as stairs so it keeps the slope.
    weather(b, Region.corners((roof.min.x, PLAN.eave_y, roof.min.z), (roof.max.x, PLAN.eave_y,
            roof.max.z)), "mossy_cobblestone_stairs", chance=0.3, cluster=2,
            find=list(ROOF.blocks()))
    weather(b, SITE.outset(2, y=0), GROUND, chance=0.3, cluster=2, find="grass_block",
            role=Role.ACCENT)
