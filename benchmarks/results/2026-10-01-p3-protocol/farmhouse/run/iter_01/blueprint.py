"""A plains farmhouse with an attached barn.

The house is two storeys: a rubble-stone ground floor with a front porch and a gable-end
chimney, a timber-posted plaster upper floor under a dark oak gable. The barn is taller and
deeper, butted against the house's east gable so the house roof dies into the barn's end
wall, with a stone sill wall, proud timber posts, big east doors and a hay loft.
"""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    RoofPlan,
    dormer,
    apron,
    beam,
    box,
    chimney,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    interior_wall,
    ladder,
    lean_to,
    light,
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

API_VERSION = 1

# --- palette: one choice per role per part -------------------------------------------
STONE = MaterialSet.of(
    [("cobblestone", 5), ("mossy_cobblestone", 1), ("andesite", 2)],
    trim="stone_bricks",
)
PLASTER = "calcite"
TIMBER = "dark_oak_log"
BOARDS = MaterialSet.of([("spruce_planks", 5), ("stripped_spruce_log", 1)])
ROOF = MaterialSet.of("dark_oak_stairs", secondary="spruce_slab", trim="dark_oak_planks")
FRAME = MaterialSet.of("stripped_spruce_log", secondary="spruce_slab")
DECK = "spruce_planks"
GROUND = MaterialSet.of("grass_block", secondary="dirt", trim="dirt_path")

# --- house -------------------------------------------------------------------------
H_SHELL = Region.corners((0, 1, 0), (10, 9, 8))
H_LOWER = Region.corners((0, 1, 0), (10, 5, 8))
H_UPPER = Region.corners((0, 6, 0), (10, 9, 8))
H_IN_LOW = Region.corners((1, 1, 1), (9, 4, 7))
H_IN_UP = Region.corners((1, 6, 1), (9, 9, 7))
FRONT_DOOR = (5, 1, 8)

# --- barn --------------------------------------------------------------------------
B_SHELL = Region.corners((11, 1, -2), (23, 9, 10))
B_SILL = Region.corners((11, 1, -2), (23, 2, 10))
B_BOARD = Region.corners((11, 3, -2), (23, 9, 10))
LOFT = Region.corners((12, 5, -1), (16, 5, 9))


def house(b: BuildContext) -> None:
    floor(b, Region.corners((0, 0, 0), (10, 0, 8)), DECK)
    walls(b, H_LOWER, STONE)
    walls(b, H_UPPER, PLASTER)
    quoins(b, H_LOWER, "stone_bricks", reserve=[])
    for corner in H_UPPER.corners_at():
        pillar(b, corner, TIMBER)
    floor(b, Region.corners((1, 5, 1), (9, 5, 7)), DECK)

    # timber posts standing proud on the plaster, kept clear of the windows
    up_s = H_UPPER.face(Direction.SOUTH)
    up_n = H_UPPER.face(Direction.NORTH)
    for face, out in ((up_s, Direction.SOUTH), (up_n, Direction.NORTH)):
        z = face.min.z
        wall_relief(
            b,
            face,
            TIMBER,
            outward=out,
            reserve=[Region.corners((0, 6, z), (3, 9, z)), Region.corners((7, 6, z), (10, 9, z))],
            pitch=4,
        )

    # openings: front door, flanking windows, upper windows, gable windows
    door(b, FRONT_DOOR, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners((5, 1, 8), (5, 2, 8)), FRAME, outward=Direction.SOUTH,
                   glazing=None, sill=False)
    for x in (2, 8):
        framed_opening(b, Region.corners((x, 2, 8), (x, 4, 8)), FRAME, outward=Direction.SOUTH,
                       shutters="spruce_trapdoor")
        framed_opening(b, Region.corners((x, 2, 0), (x, 4, 0)), FRAME, outward=Direction.NORTH,
                       shutters="spruce_trapdoor")
        framed_opening(b, Region.corners((x, 7, 8), (x, 8, 8)), FRAME, outward=Direction.SOUTH)
        framed_opening(b, Region.corners((x, 7, 0), (x, 8, 0)), FRAME, outward=Direction.NORTH)
    for z in (1, 7):
        framed_opening(b, Region.corners((0, 2, z), (0, 3, z)), FRAME, outward=Direction.WEST)
        framed_opening(b, Region.corners((0, 7, z), (0, 8, z)), FRAME, outward=Direction.WEST,
                       sill=False)

    roof = gable_roof(b, H_SHELL, ROOF, ends=PLASTER)
    roof_trim(b, roof, MaterialSet.of("spruce_stairs", secondary="spruce_slab",
                                      trim="dark_oak_planks"),
              fascia=False)
    plan = RoofPlan.gable(H_SHELL)
    for x0 in (1, 7):
        for z, out in ((8, Direction.SOUTH), (0, Direction.NORTH)):
            y0 = plan.skin_y(x0 + 1, z) + 1
            dormer(b, Region.corners((x0, y0, z), (x0 + 2, y0 + 1, z)), ROOF,
                   outward=out, walls=PLASTER)

    # front porch on the ground floor
    lean_to(b, Region.corners((4, 1, 8), (6, 5, 8)), MaterialSet.of("spruce_stairs",
            secondary="spruce_slab"), outward=Direction.SOUTH, depth=2,
            posts="stripped_spruce_log")
    floor(b, Region.corners((4, 0, 9), (6, 0, 10)), "spruce_planks")

    # gable-end chimney with its fire opening into the kitchen
    chimney(b, Region.corners((-1, 0, 3), (1, 18, 5)), MaterialSet.of(
        STONE, secondary="bricks", trim="stone_bricks", accent="stone_bricks"),
        firebox=Direction.EAST, hearth=1)

    # ground floor: stair up the north wall, table, counter, lamps
    stairwell(b, Region.corners((4, 1, 1), (8, 5, 1)), "spruce_stairs", facing=Direction.EAST,
              railing="spruce_fence")
    furnish(b, Region.corners((6, 1, 5), (7, 2, 7)), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.NORTH)
    furnish(b, Region.corners((9, 1, 2), (9, 2, 5)), MaterialSet.of(
        [("barrel", 1), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, H_IN_LOW, "lantern[hanging=true]", pitch=4)

    # upper floor: two bedrooms split by a partition with a doorway
    interior_wall(b, Region.corners((5, 6, 2), (5, 9, 7)), "spruce_planks")
    doorway(b, Region.corners((5, 6, 4), (5, 7, 4)))
    furnish(b, Region.corners((2, 6, 1), (3, 6, 3)), MaterialSet.of(
        "red_bed", secondary="spruce_trapdoor", trim="brown_carpet"),
        cluster=Cluster.BED, facing=Direction.SOUTH)
    furnish(b, Region.corners((7, 6, 5), (8, 6, 7)), MaterialSet.of(
        "blue_bed", secondary="barrel", trim="white_carpet"),
        cluster=Cluster.BED, facing=Direction.NORTH)
    light(b, (4, 6, 7), "lantern")
    light(b, (9, 6, 4), "lantern")


def barn(b: BuildContext) -> None:
    floor(b, Region.corners((11, 0, -2), (23, 0, 10)),
          [("coarse_dirt", 3), ("gravel", 1), ("spruce_planks", 2)])
    walls(b, B_SILL, STONE)
    walls(b, B_BOARD, BOARDS)
    for corner in B_SHELL.corners_at():
        pillar(b, corner, TIMBER)
    floor(b, LOFT, DECK)

    # proud posts on the long sides
    for x in (15, 19):
        pillar(b, Region.corners((x, 1, 11), (x, 9, 11)), TIMBER)
        pillar(b, Region.corners((x, 1, -3), (x, 9, -3)), TIMBER)

    roof = gable_roof(b, B_SHELL, ROOF, ridge=Ridge.EAST_WEST, ends=BOARDS)
    roof_trim(b, roof, MaterialSet.of("spruce_stairs", secondary="spruce_slab",
                                      trim="dark_oak_planks"),
              fascia=False)
    for z in (0, 8):
        pillar(b, Region.corners((24, 1, z), (24, 12, z)), TIMBER)

    # big doors on the east gable, a man door on the south
    doorway(b, Region.corners((23, 1, 3), (23, 4, 5)), TIMBER)
    framed_opening(b, Region.corners((23, 10, 4), (23, 11, 4)), FRAME, outward=Direction.EAST,
                   glazing="spruce_trapdoor[open=true,facing=east]")
    door(b, (21, 1, 10), Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners((21, 1, 10), (21, 2, 10)), FRAME, outward=Direction.SOUTH,
                   glazing=None, sill=False)
    for x in (13, 17):
        for z, out in ((10, Direction.SOUTH), (-2, Direction.NORTH)):
            framed_opening(b, Region.corners((x, 3, z), (x, 4, z)), FRAME, outward=out,
                           shutters="spruce_trapdoor", sill=False)
    framed_opening(b, Region.corners((21, 3, -2), (21, 4, -2)), FRAME, outward=Direction.NORTH,
                   shutters="spruce_trapdoor", sill=False)
    for x in (13, 17, 21):
        for z, out in ((10, Direction.SOUTH), (-2, Direction.NORTH)):
            framed_opening(b, Region.corners((x, 6, z), (x, 7, z)), FRAME, outward=out,
                           sill=False)

    # through-door from the kitchen into the barn
    box(b, Region.corners((10, 1, 7), (11, 2, 7)), "air")
    door(b, (10, 1, 7), Direction.EAST, "spruce_door")
    box(b, Region.corners((10, 6, 3), (11, 7, 3)), "air")
    door(b, (10, 6, 3), Direction.EAST, "spruce_door")

    # loft: ladder, rail, hay
    ladder(b, Region.corners((12, 1, 1), (12, 5, 1)), facing=Direction.EAST)
    beam(b, Region.corners((16, 6, -1), (16, 6, 9)), "spruce_fence")
    box(b, Region.corners((12, 6, 4), (14, 7, 9)), "hay_block")
    box(b, Region.corners((12, 6, -1), (13, 6, 0)), "hay_block")

    # stalls along the north wall, hay and feed on the floor
    for x in (18, 21):
        beam(b, Region.corners((x, 1, -1), (x, 1, 1)), "spruce_fence")
    box(b, Region.corners((19, 1, -1), (20, 1, -1)), "hay_block")
    box(b, Region.corners((22, 1, 7), (22, 2, 9)), "hay_block")
    place(b, (13, 1, 9), "composter")
    place(b, (14, 1, 9), "barrel")
    place(b, (19, 1, 9), "cauldron")
    light(b, (18, 2, 1), "lantern")
    light(b, (21, 2, 1), "lantern")
    for z in (2, 6):
        light(b, (14, 4, z), "lantern[hanging=true]")
    light(b, (15, 6, 1), "lantern")
    light(b, (16, 7, 6), "lantern")


def build(b: BuildContext) -> None:
    apron(b, Region.corners((0, 0, 0), (10, 0, 8)), GROUND, margin=3, path=Direction.SOUTH)
    apron(b, Region.corners((11, 0, -2), (23, 0, 10)), GROUND, margin=2, path=Direction.EAST)
    house(b)
    barn(b)
    # yard: hay stacked beside the barn doors, pumpkins by the porch
    box(b, Region.corners((24, 1, 1), (24, 2, 1)), "hay_block")
    place(b, (24, 1, 7), "hay_block")
    place(b, (25, 1, 1), "hay_block")
    place(b, (3, 1, 10), "pumpkin")
    place(b, (7, 1, 10), "carved_pumpkin[facing=south]")
    place(b, (2, 1, 10), "potted_red_tulip")
