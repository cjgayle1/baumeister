"""A two-storey timber-framed house with an attic: a stone ground storey, a jettied
dark-oak-framed upper storey with calcite infill, a timber gable roof over an attic loft,
a stone stack on the east gable and an open lean-to on the west."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    Ridge,
    Role,
    apron,
    beam,
    chimney,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    interior_wall,
    doorway,
    lean_to,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    replace,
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
# The roof table's skin held to its spruce, so the slope reads as one field; the dark oak goes
# on deliberately as the eave course, the barge boards and the ridge.
ROOF = MaterialSet.of("spruce_stairs", secondary=[("spruce_planks", 3), ("dark_oak_planks", 1)],
                      trim="dark_oak_slab", accent="moss_block")
TRIM = STYLE.materials(Part.TRIM)
FRAME = STYLE.materials(Part.FRAME)
FLOOR = STYLE.materials(Part.FLOOR)
GROUND_SET = STYLE.materials(Part.GROUND)
# The plinth table's ring without its drip slab, so nothing stands in front of the low glazing.
PLINTH = MaterialSet.of([("cobbled_deepslate", 3), ("mossy_cobblestone", 2), ("tuff", 1)])
# Plaster infill between the frame, allowed only in a timber upper storey or gable.
PLASTER = "calcite"
# Upper windows: glass set straight into the plaster panel, so the bay reads white around it.
PANEL_WINDOW = MaterialSet.of(PLASTER, secondary="andesite_slab")
# The stack in the wall table's clean stones; moss is weathered onto its foot only.
STACK_STONE = MaterialSet.of([("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
                             secondary=[("mossy_cobblestone", 3), ("cobbled_deepslate", 2)],
                             trim="stone_brick_slab", accent="cracked_stone_bricks")
# The outshot's pent roof in the roof's spruce, a slab on each downhill cell.
OUTSHOT_ROOF = MaterialSet.of("spruce_stairs", secondary="spruce_slab")
# Ground-storey windows dressed in the wall's quoin stone, so the base reads as stone.
STONE_FRAME = MaterialSet.of([("stone_bricks", 4), ("mossy_stone_bricks", 2)], secondary="andesite_slab")
FIREPLACE = MaterialSet.of("dark_oak_log", secondary="stone_bricks", trim="dark_oak_slab")

# The east wall line: four framed bays of four, so the long side runs 17 against a 9 and 11 span.
E = 16
# Ground storey: stone, 17 x 9.
GROUND_DECK = Region.corners((0, 0, 0), (E, 0, 8))
GROUND = Region.corners((0, 1, 0), (E, 4, 8))
GROUND_ROOM = Region.corners((1, 1, 1), (E - 1, 4, 7))
# Upper storey: jettied one cell north and south, 17 x 11, walls run past the attic deck.
UPPER_DECK = Region.corners((0, 5, -1), (E, 5, 9))
UPPER = Region.corners((0, 6, -1), (E, 11, 9))
WEST_CHAMBER = Region.corners((1, 6, 0), (6, 9, 8))
EAST_CHAMBER = Region.corners((8, 6, 0), (E - 1, 9, 8))
PARTITION = Region.corners((7, 6, 0), (7, 9, 8))
ATTIC_DECK = Region.corners((1, 10, 0), (E - 1, 10, 8))
# The flights: ground to upper rising east along the north wall, upper to attic rising west.
GROUND_FLIGHT = Region.corners((6, 1, 1), (10, 5, 1))
UPPER_FLIGHT = Region.corners((2, 6, 0), (6, 10, 0))
PARTITION_DOOR = Region.corners((7, 6, 4), (7, 7, 4))
# The stack straddles the east wall; the lean-to leans on the west.
STACK = Region.corners((E, 0, 3), (E + 2, 21, 5))
FIREBOX_FACE = Region.corners((E, 1, 3), (E, 2, 5))
DOOR_AT = (6, 1, 8)
DOOR_BAY = Region.corners((5, 1, 8), (7, 3, 8))
WEST_DOOR_AT = (0, 1, 4)
WEST_DOOR_BAY = Region.corners((0, 1, 3), (0, 3, 5))
LEAN_TO_FLOOR = Region.corners((-3, -1, 0), (-1, 0, 8))

POST_X = (0, 4, 8, 12, 16)
WINDOW_X = (2, 6, 10, 14)
ROOF_PLAN = RoofPlan.gable(UPPER, pitch=1, overhang=1, ridge=Ridge.EAST_WEST)


def build(b: BuildContext) -> None:
    # Ground and the stone storey.
    apron(b, Region.corners((0, 0, 0), (E, 4, 8)), GROUND_SET, margin=2, path=Direction.SOUTH)
    floor(b, LEAN_TO_FLOOR, FLOOR, thickness=2, role=Role.ACCENT)
    floor(b, GROUND_DECK, FLOOR)
    walls(b, GROUND, WALL)
    weather(b, GROUND.face(Direction.DOWN), WALL, chance=0.5,
            cluster=2, role=Role.SECONDARY)
    weather(b, Region.corners((0, 2, 0), (E, 2, 8)), WALL, chance=0.25, cluster=2,
            role=Role.SECONDARY)
    quoins(b, GROUND, WALL, role=Role.TRIM, reserve=DOOR_BAY)
    plinth(b, GROUND, PLINTH, courses=1, reserve=[DOOR_BAY, WEST_DOOR_BAY])

    # Ground openings: door and windows south, windows north and west.
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners(DOOR_AT, (6, 2, 8)), FRAME, outward=Direction.SOUTH,
                   glazing=None)
    for x in (2, 10, 14):
        framed_opening(b, Region.corners((x, 2, 8), (x, 3, 8)), STONE_FRAME,
                       outward=Direction.SOUTH)
    for x in WINDOW_X:
        framed_opening(b, Region.corners((x, 2, 0), (x, 3, 0)), STONE_FRAME,
                       outward=Direction.NORTH)
    # The east end, lit either side of the stack.
    for z in (1, 7):
        framed_opening(b, Region.corners((E, 2, z), (E, 3, z)), STONE_FRAME,
                       outward=Direction.EAST)
    # A bench beside the front door.
    place(b, (7, 1, 10), "spruce_stairs[facing=north]")
    # Rain butts against the north wall and a barrel by the door, standing proud of the plinth.
    place(b, (6, 1, -2), "barrel")
    place(b, (12, 1, -2), "barrel")
    place(b, (12, 1, 10), "barrel")

    # Jetty posts carrying the upper storey out over the stone.
    for x in POST_X:
        pillar(b, Region.corners((x, 1, 9), (x, 4, 9)), FRAME)
        pillar(b, Region.corners((x, 1, -1), (x, 4, -1)), FRAME)

    # Upper deck, the bressummer ring proud of the jetty, and the framed upper storey.
    floor(b, UPPER_DECK, FLOOR, role=Role.SECONDARY)
    beam(b, Region.corners((-1, 5, 10), (E + 1, 5, 10)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((-1, 5, -2), (E + 1, 5, -2)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((-1, 5, -1), (-1, 5, 9)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((E + 1, 5, -1), (E + 1, 5, 9)), FRAME, role=Role.TRIM)
    walls(b, UPPER, PLASTER)
    for edge in UPPER.corners_at():
        pillar(b, edge, FRAME)
    beam(b, Region.corners((0, 11, -1), (E, 11, -1)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((0, 11, 9), (E, 11, 9)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((0, 11, 0), (0, 11, 8)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((E, 11, 0), (E, 11, 8)), FRAME, role=Role.TRIM)
    for x in POST_X:
        pillar(b, Region.corners((x, 6, 10), (x, 11, 10)), FRAME)
        pillar(b, Region.corners((x, 6, -2), (x, 11, -2)), FRAME)
    for z in (1, 7):
        pillar(b, Region.corners((-1, 6, z), (-1, 11, z)), FRAME)
        pillar(b, Region.corners((E + 1, 6, z), (E + 1, 11, z)), FRAME)
    for x in WINDOW_X:
        framed_opening(b, Region.corners((x, 7, 9), (x, 8, 9)), PANEL_WINDOW,
                       outward=Direction.SOUTH, sill=False)
        framed_opening(b, Region.corners((x, 7, -1), (x, 8, -1)), PANEL_WINDOW,
                       outward=Direction.NORTH, sill=False)
        place(b, (x, 6, 10), "andesite_slab[type=top]")
        place(b, (x, 6, -2), "andesite_slab[type=top]")
    framed_opening(b, Region.corners((0, 7, 4), (0, 8, 4)), FRAME, outward=Direction.WEST)
    for z in (0, 8):
        framed_opening(b, Region.corners((E, 7, z), (E, 8, z)), PANEL_WINDOW,
                       outward=Direction.EAST, sill=False)
        place(b, (E + 1, 6, z), "andesite_slab[type=top]")
    # A mid-rail through every panel at the window heads.
    beam(b, Region.corners((0, 9, -1), (E, 9, -1)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((0, 9, 9), (E, 9, 9)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((0, 9, 0), (0, 9, 8)), FRAME, role=Role.TRIM)
    beam(b, Region.corners((E, 9, 0), (E, 9, 8)), FRAME, role=Role.TRIM)
    # A lantern hung from the jetty beam beside the front door.
    light(b, (5, 4, 10), "lantern[hanging=true]")

    # Roof, its trim, gable posts, an attic window in the west gable and the dormers.
    roof = gable_roof(b, UPPER, ROOF, pitch=1, overhang=1, ridge=Ridge.EAST_WEST, ends=PLASTER)
    replace(b, Region.corners((-1, 12, -2), (E + 1, 12, 10)), "spruce_stairs", "dark_oak_stairs")
    roof_trim(b, roof, TRIM, fascia=False)
    # The gable posts carry the proud posts of the storey below up under the verge.
    for x, gx in ((0, -1), (E, E + 1)):
        for z in (1, 7):
            top = ROOF_PLAN.skin_y(x, z) - 1
            pillar(b, Region.corners((gx, 12, z), (gx, top, z)), FRAME)
    framed_opening(b, Region.corners((0, 12, 4), (0, 13, 4)), FRAME, outward=Direction.WEST,
                   shutters="dark_oak_trapdoor")
    # One plaster dormer a slope, off-centre in opposite directions, from the eave line, with
    # one framed light in its front like every other opening.
    for x0, plane, outward in ((7, -2, Direction.NORTH), (5, 10, Direction.SOUTH)):
        y0 = ROOF_PLAN.skin_y(x0 + 2, plane) + 1
        dormer(b, Region.corners((x0, y0, plane), (x0 + 4, y0 + 2, plane)), ROOF,
               outward=outward, walls=PLASTER, glazing=None, overhang=0)
        framed_opening(b, Region.corners((x0 + 2, y0, plane), (x0 + 2, y0 + 1, plane)), FRAME,
                       outward=outward, sill=False)
    # A dark fascia board on the eave, broken where each post rises into it.
    for x in range(-1, E + 2):
        if x not in POST_X:
            place(b, (x, 12, -3), "dark_oak_trapdoor[facing=north,open=true]")
            place(b, (x, 12, 11), "dark_oak_trapdoor[facing=south,open=true]")
    # Moss in clumps along the shaded north eave and down one bay under the ridge.
    weather(b, Region.corners((-1, 12, -2), (E + 1, 12, -2)), ROOF, chance=0.4, cluster=1,
            role=Role.ACCENT, reshape=True, find=["spruce_stairs", "dark_oak_stairs"])
    weather(b, Region.corners((13, 13, -1), (15, 15, 1)), ROOF, chance=0.35, cluster=1,
            role=Role.ACCENT, reshape=True, find="spruce_stairs")

    # The woodshed outshot on the west gable: stone ends, a spruce pent roof, a door through.
    lean_to(b, Region.corners((0, 1, 1), (0, 4, 7)), OUTSHOT_ROOF, outward=Direction.WEST,
            depth=3, posts=FRAME, plate=False, ends=WALL)
    door(b, WEST_DOOR_AT, Direction.WEST, "spruce_door")
    framed_opening(b, Region.corners(WEST_DOOR_AT, (0, 2, 4)), FRAME, outward=Direction.WEST,
                   glazing=None, sill=False)
    for at in ((-3, 1, 2), (-3, 1, 3), (-3, 2, 2)):
        place(b, at, "hay_block")
    place(b, (-3, 1, 6), "barrel")

    # The stack on the east gable with the hall fire.
    chimney(b, STACK, STACK_STONE, batter=1, firebox=Direction.WEST, hearth=1)
    weather(b, Region.corners((E, 0, 1), (E + 4, 3, 7)), STACK_STONE, chance=0.4, cluster=2,
            role=Role.SECONDARY, find=["cobblestone", "andesite", "stone"])
    hearth(b, FIREBOX_FACE, FIREPLACE, outward=Direction.WEST)

    # Ground floor: stair, counter, table, lamps.
    stairwell(b, GROUND_FLIGHT, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence",
              stringer="spruce_planks")
    furnish(b, Region.corners((1, 1, 1), (4, 2, 1)), MaterialSet.of(
        [("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="dark_oak_slab"),
        cluster=Cluster.COUNTER, facing=Direction.SOUTH)
    furnish(b, Region.corners((2, 1, 4), (4, 2, 5)), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.EAST)
    light_rhythm(b, GROUND_ROOM, "lantern[hanging=true]", pitch=4)

    # Upper floor: two chambers, the attic flight, beds and lamps.
    interior_wall(b, PARTITION, "spruce_planks")
    doorway(b, PARTITION_DOOR)
    floor(b, ATTIC_DECK, FLOOR, role=Role.SECONDARY)
    stairwell(b, UPPER_FLIGHT, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence",
              stringer="spruce_planks")
    furnish(b, Region.corners((1, 6, 6), (3, 6, 7)), MaterialSet.of(
        "red_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED, facing=Direction.EAST)
    furnish(b, Region.corners((E - 3, 6, 6), (E - 1, 6, 7)), MaterialSet.of(
        "blue_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED, facing=Direction.WEST)
    light_rhythm(b, WEST_CHAMBER, "lantern[hanging=true]", pitch=4)
    light_rhythm(b, EAST_CHAMBER, "lantern[hanging=true]", pitch=4)

    # Attic loft: a bed under the ridge, stores, a standing lamp.
    furnish(b, Region.corners((E - 4, 11, 3), (E - 2, 11, 4)), MaterialSet.of(
        "white_bed", secondary="barrel", trim="brown_carpet"),
        cluster=Cluster.BED, facing=Direction.WEST)
    for z in (3, 5):
        place(b, (1, 11, z), "barrel")
    light(b, (6, 11, 4), "lantern")
    light(b, (2, 11, 6), "lantern")
