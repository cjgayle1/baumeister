"""A stone cottage: mottled cobble walls on a plinth, a moss-grown gable roof with dormers, a stone chimney."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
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
    light_rhythm,
    place,
    plinth,
    quoins,
    roof_trim,
    wall_relief,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

STONE = MaterialSet.of(
    [("cobblestone", 5), ("mossy_cobblestone", 2), ("stone", 1)],
    trim="stone_bricks",
)
QUOIN = MaterialSet.of([("stone_bricks", 3), ("mossy_stone_bricks", 1)])
BASE = MaterialSet.of([("mossy_cobblestone", 1), ("cobblestone", 1)], trim="stone_brick_slab")
ROOF = MaterialSet.of(
    [("cobblestone_stairs", 3), ("mossy_cobblestone_stairs", 2)],
    trim="mossy_cobblestone",
)
ROOF_LOW = MaterialSet.of(
    [("cobblestone_stairs", 3), ("mossy_cobblestone_stairs", 2)],
    secondary=[("cobblestone_slab", 3), ("mossy_cobblestone_slab", 2)],
)
MOSS = MaterialSet.of([("moss_block", 2), ("mossy_cobblestone", 1)])
FRAME = MaterialSet.of("stripped_spruce_log", secondary="spruce_slab")
EAVES = MaterialSet.of("spruce_stairs", secondary="spruce_slab")

DECK = Region.sized((0, 0, 0), width=13, height=1, length=9)
SHELL = Region.sized((0, 1, 0), width=13, height=5, length=9)
DOOR_AT = (6, 1, 8)
DOOR_BAY = Region.corners((5, 1, 8), (7, 3, 8))


def window(b: BuildContext, x: int, z: int, outward: Direction) -> None:
    """One shuttered two-high window in a long wall."""
    framed_opening(b, Region.corners((x, 2, z), (x, 3, z)), FRAME,
                   outward=outward, shutters="spruce_trapdoor")


def build(b: BuildContext) -> None:
    apron(b, Region.sized((0, 0, 0), width=13, height=6, length=9), MaterialSet.of("grass_block", secondary="dirt", trim="dirt_path"),
          margin=3, path=Direction.SOUTH, path_width=1)
    floor(b, DECK, MaterialSet.of([("spruce_planks", 3), ("oak_planks", 1)]))
    walls(b, SHELL, STONE)
    # Bays under the middle openings break the base course into short runs.
    plinth(b, SHELL, BASE, courses=1, reserve=[
        DOOR_BAY,
        Region.corners((5, 1, 0), (7, 3, 0)),
        Region.corners((0, 1, 3), (0, 3, 5)),
    ])
    quoins(b, SHELL, QUOIN)
    # Buttresses between the openings, clearing the plinth by one.
    for x in (4, 8):
        for z, outward in ((0, Direction.NORTH), (8, Direction.SOUTH)):
            wall_relief(b, Region.corners((x, 1, z), (x, 5, z)), QUOIN,
                        outward=outward, outset=2, margin=0)
    wall_relief(b, Region.corners((0, 1, 4), (0, 4, 4)), QUOIN,
                outward=Direction.WEST, outset=2, margin=0)

    # Front: the door in the middle, a window either side.
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners((6, 1, 8), (6, 2, 8)),
                   MaterialSet.of("stripped_spruce_log", secondary="stone_brick_slab"),
                   outward=Direction.SOUTH, glazing=None)
    for x in (2, 10):
        window(b, x, 8, Direction.SOUTH)
    # Back: three windows.
    for x in (2, 6, 10):
        window(b, x, 0, Direction.NORTH)
    # West gable: two windows.
    for z in (2, 6):
        framed_opening(b, Region.corners((0, 2, z), (0, 3, z)), FRAME,
                       outward=Direction.WEST, shutters="spruce_trapdoor")

    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends=STONE)
    # A loft light in the west gable, over the buttress.
    framed_opening(b, Region.corners((0, 6, 4), (0, 7, 4)), FRAME,
                   outward=Direction.WEST, shutters="spruce_trapdoor")
    roof_trim(b, roof, EAVES, ridge=False)
    plan = RoofPlan.gable(SHELL)

    # A dormer on each slope, over the middle of the room.
    for z, outward in ((8, Direction.SOUTH), (0, Direction.NORTH)):
        sill = plan.skin_y(6, z) + 1
        dormer(b, Region.corners((5, sill, z), (7, sill + 1, z)), ROOF,
               outward=outward, walls=STONE)

    # Chimney straddling the east gable, the fire opening west into the room.
    stack = Region.corners((12, 0, 3), (14, plan.ridge_y + 3, 5))
    chimney(b, stack, MaterialSet.of(STONE, secondary="stone_bricks", trim="stone_brick_slab",
                                     accent="cobblestone_wall"),
            batter=1, firebox=Direction.WEST, hearth=1)
    hearth(b, Region.corners((12, 1, 3), (12, 2, 5)),
           MaterialSet.of("stripped_spruce_log", secondary="stone_bricks", trim="spruce_slab"),
           outward=Direction.WEST)

    # A woodshed outshot on the north and a porch canopy over the door, both
    # carried down off the eave.
    lean_to(b, Region.corners((3, 1, 0), (9, 7, 0)), ROOF_LOW, outward=Direction.NORTH,
            depth=3, posts="spruce_fence", plate=False)
    lean_to(b, Region.corners((4, 1, 8), (8, 7, 8)), ROOF_LOW, outward=Direction.SOUTH,
            depth=2, posts="spruce_fence", plate=False)

    # Split logs stacked under the woodshed.
    for x, y in ((5, 1), (6, 1), (7, 1), (5, 2), (7, 2)):
        place(b, (x, y, -3), "spruce_log[axis=z]")

    # Moss grows over the roof in patches; weathered last so nothing overwrites it.
    weather(b, roof, MOSS, chance=0.35, cluster=1,
            find=["cobblestone_stairs", "mossy_cobblestone_stairs"], reshape=True)

    # Interior: a bed nook, a table under the back window, a counter by the door.
    room = SHELL.inset(1, y=0)
    furnish(b, Region.corners((1, 1, 1), (3, 1, 2)),
            MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
            cluster=Cluster.BED, facing=Direction.EAST)
    furnish(b, Region.corners((6, 1, 1), (7, 2, 3)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.SOUTH)
    furnish(b, Region.corners((1, 1, 7), (4, 2, 7)),
            MaterialSet.of([("barrel", 2), ("crafting_table", 1), ("furnace", 1)],
                           secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.NORTH)
    light_rhythm(b, room, "wall_torch", pitch=4)
