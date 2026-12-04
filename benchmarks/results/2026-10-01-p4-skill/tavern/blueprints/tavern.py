"""A tavern: a stone common room below, a jettied timber-and-plaster storey of guest rooms above."""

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
    ceiling,
    chimney,
    door,
    dormer,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hearth,
    interior_wall,
    lean_to,
    light,
    light_rhythm,
    pillar,
    place,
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
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)
PLASTER = "calcite"
# Dressed stone for the piers and the ground-floor jambs: the wall's trim, without its mossy share,
# so the ageing goes only where weather() lays it.
DRESSED = MaterialSet.of("stone_bricks", secondary=FRAME.blocks(Role.SECONDARY)[0])
# The stack: the wall's own stone, without the mossy share, so the ageing goes only where it is laid.
STACK_STONE = MaterialSet.of(
    [("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
    secondary=WALL.blocks(Role.SECONDARY)[1], trim="stone_brick_slab", accent="stone_bricks",
)

# Ground storey: stone, 13 x 9.
GROUND_DECK = Region.corners((0, 0, 0), (12, 0, 8))
GROUND_SHELL = Region.corners((0, 1, 0), (12, 4, 8))
COMMON = GROUND_SHELL.inset(1, y=0)
# Upper storey: jettied one cell over both long sides.
UPPER_DECK = Region.corners((0, 5, -1), (12, 5, 9))
UPPER_SHELL = Region.corners((0, 6, -1), (12, 10, 9))
UPPER = UPPER_SHELL.inset(1, y=0)
UPPER_CEILING = Region.corners((1, 10, 0), (11, 10, 8))
# West gable stack: a broad base round the inglenook to the eave, a narrower flue above it.
STACK = Region.corners((-2, 0, 2), (0, 10, 6))
FLUE = Region.corners((-2, 10, 3), (0, 19, 5))
# Two wall dormers on the south slope, over the outer guest rooms, standing on the wall line.
DORMER_X = ((1, 3), (9, 11))
DORMER_Z = 9

DOOR = (6, 1, 8)
DOOR_HOLE = Region.corners((6, 1, 8), (6, 2, 8))
DOOR_BAY = DOOR_HOLE.outset(1, y=0, z=0)

POST_X = (0, 4, 8, 12)


def build(b: BuildContext) -> None:
    # Ground and decks.
    apron(b, Region.corners((0, 0, 0), (12, 4, 8)), GROUND, margin=2, path=Direction.SOUTH,
          reserve=DOOR_BAY)
    floor(b, GROUND_DECK, FLOOR)

    # Stone ground storey.
    walls(b, GROUND_SHELL, WALL)
    quoins(b, GROUND_SHELL, WALL, role=Role.TRIM)

    # Jetty: plank deck over the stone, a sill beam round its edge, posts under the overhang.
    floor(b, UPPER_DECK, FLOOR, role=Role.SECONDARY)
    walls(b, UPPER_DECK, FRAME, role=Role.TRIM)
    for x in POST_X:
        pillar(b, Region.corners((x, 1, 9), (x, 4, 9)), DRESSED)
        pillar(b, Region.corners((x, 1, -1), (x, 4, -1)), DRESSED)

    # Timber-framed plaster upper storey.
    walls(b, UPPER_SHELL, PLASTER)
    for x in POST_X:
        pillar(b, Region.corners((x, 6, 10), (x, 10, 10)), FRAME)
        pillar(b, Region.corners((x, 6, -2), (x, 10, -2)), FRAME)
    for z in (-1, 4, 9):
        pillar(b, Region.corners((13, 6, z), (13, 10, z)), FRAME)
    for corner in UPPER_SHELL.corners_at():
        pillar(b, corner, FRAME)

    # Roof.
    roof = gable_roof(b, UPPER_SHELL, ROOF, pitch=1, overhang=1, ends=PLASTER)
    roof_trim(b, roof, TRIM)
    # Over the ceiling the roof is packed solid in its own backing boards: no void under the skin.
    plan = RoofPlan.gable(UPPER_SHELL, pitch=1, overhang=1)
    for z in range(UPPER_SHELL.min.z, UPPER_SHELL.max.z + 1):
        top = plan.skin_y(1, z) - 1
        if top > UPPER_CEILING.max.y:
            box(b, Region.corners((1, 11, z), (11, top, z)), ROOF, role=Role.SECONDARY)
    for x0, x1 in DORMER_X:
        start = plan.skin_y(x0, DORMER_Z) + 1
        made = dormer(b, Region.corners((x0, start, DORMER_Z), (x1, start + 1, DORMER_Z)), ROOF,
                      outward=Direction.SOUTH,
                      walls=ROOF.blocks(Role.SECONDARY)[1])
        # Pack the void the dormer cut behind its face, under its own roof, like the rest.
        for x in range(x0 + 1, x1):
            for z in range(made.min.z, DORMER_Z):
                column = [y for y in range(start, made.max.y + 1)
                          if b.get_block(x, y, z).name == "minecraft:air"]
                covered = [y for y in column
                           if any(b.get_block(x, above, z).name != "minecraft:air"
                                  for above in range(y + 1, made.max.y + 1))]
                for y in covered:
                    box(b, Region.corners((x, y, z), (x, y, z)), ROOF, role=Role.SECONDARY)

    # A lean-to keg store against the east gable, under the bar.
    lean_to(b, Region.corners((12, 1, 2), (12, 4, 7)), MaterialSet.of(ROOF, secondary="spruce_slab"),
            outward=Direction.EAST, depth=2, posts=FRAME, plate=False)
    for z in (3, 4, 5):
        place(b, (13, 1, z), "barrel[facing=up]")

    # Door and windows.
    doorway(b, DOOR_HOLE)
    door(b, DOOR, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, DRESSED, outward=Direction.SOUTH, glazing=None)
    shutters = FRAME.blocks(Role.ACCENT)[0]
    sill = f"{FRAME.blocks(Role.SECONDARY)[0]}[type=top]"
    ground = [((x, 2, 8), Direction.SOUTH) for x in (2, 10)]
    ground += [((x, 2, 0), Direction.NORTH) for x in (2, 6, 10)]
    ground += [((12, 2, z), Direction.EAST) for z in (2, 6)]
    upper = [((x, 7, 9), Direction.SOUTH) for x in (2, 6, 10)]
    upper += [((x, 7, -1), Direction.NORTH) for x in (2, 6, 10)]
    upper += [((12, 7, z), Direction.EAST) for z in (1, 7)]
    for windows, frame, leaves in ((ground, DRESSED, None), (upper, FRAME, shutters)):
        for (x, y, z), outward in windows:
            framed_opening(b, Region.corners((x, y, z), (x, y + 1, z)), frame, outward=outward,
                           shutters=leaves, sill=False)
            dx, _, dz = outward.step
            place(b, (x + dx, y - 1, z + dz), sill)

    # The west stack and the common-room hearth.
    chimney(b, STACK, STACK_STONE, firebox=Direction.EAST, hearth=1, flue=False)
    chimney(b, FLUE, STACK_STONE, batter=0, flue=False)
    hearth(b, Region.corners((0, 1, 2), (0, 2, 6)), MaterialSet.of(
        "dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab"), outward=Direction.EAST)

    # Stair along the north wall, rising east to the upper corridor.
    stairwell(b, Region.corners((6, 1, 1), (10, 5, 1)), "spruce_stairs", facing=Direction.EAST,
              railing="dark_oak_fence")

    # Common room: two tables, the bar counter along the east wall, hanging lanterns.
    table = MaterialSet.of("spruce_slab", secondary="dark_oak_fence", trim="spruce_stairs")
    furnish(b, Region.corners((3, 1, 4), (4, 2, 6)), table, cluster=Cluster.TABLE,
            facing=Direction.NORTH)
    furnish(b, Region.corners((7, 1, 4), (8, 2, 6)), table, cluster=Cluster.TABLE,
            facing=Direction.NORTH)
    furnish(b, Region.corners((11, 1, 3), (11, 2, 7)),
            MaterialSet.of([("barrel", 3), ("smoker", 1)], secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, COMMON, "lantern[hanging=true]", pitch=4)

    # Upper floor: corridor to the north, three guest rooms to the south.
    ceiling(b, UPPER_CEILING, FLOOR, role=Role.SECONDARY)
    interior_wall(b, Region.corners((1, 6, 4), (11, 9, 4)), "spruce_planks")
    for x in (4, 8):
        interior_wall(b, Region.corners((x, 6, 5), (x, 9, 8)), "spruce_planks")
    bed = MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet")
    for x in (2, 6, 10):
        doorway(b, Region.corners((x, 6, 4), (x, 7, 4)))
        door(b, (x, 6, 4), Direction.NORTH, "spruce_door")
        furnish(b, Region.corners((x - 1, 6, 6), (x, 6, 8)), bed, cluster=Cluster.BED,
                facing=Direction.NORTH)
        light(b, (x + 1, 6, 5), "lantern")
    for x in (1, 5):
        light(b, (x, 6, 0), "lantern")

    # Under the jetty: lanterns and the tavern sign by the door.
    light(b, (5, 4, 9), "lantern[hanging=true]")
    place(b, (7, 4, 9), "dark_oak_hanging_sign[rotation=0]")

    # Ageing: damp at the wall foot, moss at the eaves, damp ground along the walls.
    weather(b, Region.corners((-1, 1, -1), (13, 2, 9)), WALL, chance=0.5, cluster=2,
            find=list(WALL.blocks()), role=Role.SECONDARY)
    weather(b, Region.corners((-4, 0, 0), (0, 3, 8)), WALL, chance=0.4, cluster=2,
            find=list(STACK_STONE.blocks()), role=Role.SECONDARY)
    weather(b, GROUND_SHELL, WALL, chance=0.05, cluster=1, find=list(WALL.blocks()),
            role=Role.ACCENT)
    # Moss on the roof where water sits: clumps along the south eave under the dormers, a little
    # on the north eave, and in the angle behind the west stack.
    weather(b, Region.corners((-1, 11, 8), (13, 13, 10)), ROOF, chance=0.35, cluster=2,
            find=list(ROOF.blocks()), reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((-1, 11, -2), (13, 12, -1)), ROOF, chance=0.15, cluster=2,
            find=list(ROOF.blocks()), reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((-1, 11, 0), (2, 17, 8)), ROOF, chance=0.5, cluster=1,
            find=list(ROOF.blocks()), reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((-2, 0, -2), (14, 0, 10)), GROUND, chance=0.4, cluster=2,
            find="grass_block", role=Role.ACCENT)
