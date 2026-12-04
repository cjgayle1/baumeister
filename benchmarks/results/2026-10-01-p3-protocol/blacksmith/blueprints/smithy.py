"""A village blacksmith's workshop: a fieldstone forge hall whose brick chimney rises through
the north slope over the forge, a storage loft lit by dormers under a deepslate gable roof,
and a half-pitch veranda across the front where the smith shoes horses."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    apron,
    box,
    chimney,
    door,
    dormer,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    lean_to,
    light_rhythm,
    place,
    quoins,
    roof_trim,
    stairwell,
    wall_relief,
    walls,
    weather,
    window_row,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# palette: fieldstone walls, stone-brick corners, spruce timber, deepslate roof, brick stack
STONE = MaterialSet.of([("cobblestone", 5), ("andesite", 2), ("mossy_cobblestone", 1)])
QUOIN = "stone_bricks"
TIMBER = "spruce_log"
FRAME = MaterialSet.of("stripped_spruce_log", secondary="spruce_slab")
ROOF = MaterialSet.of("deepslate_tile_stairs", secondary="spruce_slab", trim="deepslate_tile_slab")
VERGE = MaterialSet.of("spruce_stairs", secondary="spruce_slab", trim="deepslate_tile_slab")
GABLE = MaterialSet.of([("spruce_planks", 3), ("stripped_spruce_log", 1)])
STACK = MaterialSet.of(
    [("bricks", 4), ("stone_bricks", 1)],
    secondary="deepslate_bricks",
    trim="stone_brick_slab",
    accent="brick_wall",
)
FORGE = MaterialSet.of("stripped_spruce_log", secondary="deepslate_bricks", trim="spruce_slab")
SHED = MaterialSet.of("deepslate_tile_stairs", secondary="deepslate_tile_slab")
GROUND = MaterialSet.of("grass_block", secondary="dirt", trim=[("dirt_path", 2), ("gravel", 1)])
DECK_MAT = [("polished_andesite", 3), ("stone", 2), ("cobblestone", 1)]
LOFT_MAT = "spruce_planks"
STAIRS = MaterialSet.of("spruce_stairs", secondary="spruce_planks")

W, L, H = 13, 9, 6
MID = W // 2
DECK = Region.sized((0, 0, 0), width=W, height=1, length=L)
SHELL = Region.sized((0, 1, 0), width=W, height=H, length=L)
LOFT_Y = 5
HALL = Region.corners((1, 1, 1), (W - 2, LOFT_Y - 1, L - 2))
LOFT = Region.corners((1, LOFT_Y + 1, 1), (W - 2, LOFT_Y + 3, L - 2))

DOOR = Region.corners((MID, 1, L - 1), (MID, 2, L - 1))
DOOR_BAY = DOOR.outset(1, y=0, z=0)

# the beaten ground under the veranda
VERANDA = Region.corners((MID - 3, 0, L), (MID + 3, 0, L + 2))
# the forge stack straddles the north wall
STACK_X = (MID - 2, MID + 2)


def build(b: BuildContext) -> None:
    apron(b, DECK, GROUND, margin=3, path=Direction.SOUTH, path_width=3)
    floor(b, VERANDA, [("gravel", 2), ("cobblestone", 1)])
    floor(b, DECK, DECK_MAT)
    walls(b, SHELL, STONE)
    quoins(b, SHELL, QUOIN, reserve=DOOR_BAY)

    # spruce posts standing proud of the gable walls
    for d in (Direction.WEST, Direction.EAST):
        wall_relief(b, SHELL.face(d), TIMBER, outward=d, pitch=4)

    # loft deck and the flight up to it along the west wall
    floor(b, Region.corners((1, LOFT_Y, 1), (W - 2, LOFT_Y, L - 2)), LOFT_MAT)
    stairwell(b, Region.corners((1, 1, L - 1 - LOFT_Y), (1, LOFT_Y, L - 2)), STAIRS,
              facing=Direction.NORTH, railing="spruce_fence")

    # door with a dressed surround
    door(b, (MID, 1, L - 1), Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR, FRAME, outward=Direction.SOUTH, glazing=None)

    # windows: two either side of the porch, one in each gable wall between the posts
    window_row(b, Region.corners((0, 2, L - 1), (W - 1, 3, L - 1)), FRAME,
               outward=Direction.SOUTH, reserve=Region.corners((MID - 1, 2, L - 1), (MID + 1, 3, L - 1)), shutters="spruce_trapdoor")
    window_row(b, Region.corners((0, 2, 3), (0, 3, 5)), FRAME, outward=Direction.WEST,
               margin=0, shutters="spruce_trapdoor")
    window_row(b, Region.corners((W - 1, 2, 3), (W - 1, 3, 5)), FRAME, outward=Direction.EAST,
               margin=0, shutters="spruce_trapdoor")

    plan = RoofPlan.gable(SHELL)
    roof = gable_roof(b, SHELL, ROOF, ends=GABLE)
    roof_trim(b, roof, VERGE, fascia=False)

    # loft lights in the gables
    for x, out in ((0, Direction.WEST), (W - 1, Direction.EAST)):
        framed_opening(b, Region.corners((x, 8, 4), (x, 9, 4)), FRAME, outward=out)

    # the work veranda: the south slope carried on at half pitch over the shoeing bay
    lean_to(b, Region.corners((MID - 3, 1, L - 1), (MID + 3, H + 1, L - 1)), SHED,
            outward=Direction.SOUTH, depth=3, posts=TIMBER)

    # an eyebrow dormer over the door, lighting the loft
    dormer(b, Region.corners((MID - 1, H + 2, L), (MID + 1, H + 3, L)), ROOF,
           outward=Direction.SOUTH, walls=GABLE)

    # the forge stack, fire opening south into the hall
    stack = Region.corners((STACK_X[0], 0, -2), (STACK_X[1], plan.ridge_y + 3, 0))
    chimney(b, stack, STACK, firebox=Direction.SOUTH, hearth=1)
    hearth(b, Region.corners((STACK_X[0], 1, 0), (STACK_X[1], 3, 0)), FORGE,
           outward=Direction.SOUTH)
    # gather the wide firebox into a single flue above the fire
    for x in (MID - 1, MID + 1):
        box(b, Region.corners((x, 4, -1), (x, 4, -1)), "bricks")

    # lamps
    light_rhythm(b, HALL, "lantern[hanging=true]", pitch=4, margin=2)
    light_rhythm(b, LOFT, "lantern", pitch=5, margin=2)

    # the smith's kit around the forge
    place(b, (MID, 1, 4), "anvil[facing=east]")
    place(b, (MID - 2, 1, 1), "blast_furnace[facing=south]")
    place(b, (MID + 2, 1, 1), "water_cauldron[level=3]")
    place(b, (MID + 3, 1, 1), "smithing_table")
    place(b, (MID - 4, 1, 1), "grindstone[face=floor,facing=east]")
    furnish(b, Region.corners((W - 2, 1, 2), (W - 2, 2, 6)),
            MaterialSet.of(["barrel", "crafting_table", "barrel", "furnace", "barrel"],
                           secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)

    # shoeing bay under the veranda
    place(b, (MID - 2, 1, L + 1), "anvil[facing=south]")
    place(b, (MID - 2, 1, L), "water_cauldron[level=3]")
    place(b, (MID + 2, 1, L), "hay_block")
    place(b, (MID + 2, 1, L + 1), "barrel[facing=up]")

    # loft storage
    for x in (3, 4, 8, 9, 10):
        place(b, (x, LOFT_Y + 1, 1), "barrel[facing=up]")
    for z in (3, 4):
        place(b, (W - 2, LOFT_Y + 1, z), "hay_block")

    weather(b, SHELL, "mossy_cobblestone", chance=0.15, cluster=1, find="cobblestone")

