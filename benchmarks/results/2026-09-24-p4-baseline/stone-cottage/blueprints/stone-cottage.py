"""A stone cottage with a mossy roof: stone walls, a timber roof mossed at the eaves, a stack
on the north wall, a gabled porch on the south, a woodshed lean-to on the west gable and a
loft bedroom."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    Role,
    apron,
    box,
    chimney,
    door,
    doorway,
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
    replace,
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

PITCH = 1
OVERHANG = 1

# Footprint 11 x 7, ridge east-west; eave y7, ridge y11.
DECK = Region.corners((0, 0, 0), (10, 0, 6))
SHELL = Region.corners((0, 1, 0), (10, 6, 6))
ROOM = Region.corners((1, 1, 1), (9, 4, 5))
LOFT_DECK = Region.corners((1, 5, 1), (9, 5, 5))

# Gabled porch on the south, sharing the main wall at z6.
PORCH = Region.corners((4, 1, 6), (6, 6, 9))
PORCH_FLOOR = Region.corners((5, 0, 7), (5, 0, 8))
PORCH_BAY = Region.corners((3, 1, 6), (7, 3, 6))
INNER_DOOR = Region.corners((5, 1, 6), (5, 2, 6))
DOOR_AT = (5, 1, 9)
DOOR_HOLE = Region.corners((5, 1, 9), (5, 2, 9))

SOUTH_WINDOWS = [Region.corners((x, 2, 6), (x, 3, 6)) for x in (2, 8)]
NORTH_WINDOW = Region.corners((3, 2, 0), (3, 3, 0))
EAST_WINDOW = Region.corners((10, 2, 3), (10, 3, 3))
WINDOW_BAYS = [Region.corners((x - 1, 1, 6), (x + 1, 4, 6)) for x in (2, 8)]
LOFT_WINDOWS = [(Region.corners((0, 7, 3), (0, 8, 3)), Direction.WEST),
                (Region.corners((10, 7, 3), (10, 8, 3)), Direction.EAST)]
# The drip cells standing in front of the lower pane of each ground-floor window.
DRIP_AT_GLASS = [(2, 2, 7), (8, 2, 7), (3, 2, -1), (11, 2, 3)]
SHED_FLOOR = Region.corners((-2, 0, 0), (-1, 0, 6))
WOODPILE = [Region.corners((-2, 1, 1), (-1, 1, 5)), Region.corners((-1, 2, 2), (-1, 2, 4))]

STAIR = Region.corners((1, 1, 1), (5, 5, 1))
STACK = Region.corners((7, 0, -2), (9, 13, 0))
# The stack in the wall's clean stones only, so ageing stays low where the weathering puts it.
STACK_STONE = MaterialSet.of([("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
                             secondary="cobbled_deepslate", trim="stone_bricks")
FIREPLACE = Region.corners((7, 1, 0), (9, 2, 0))


def build(b: BuildContext) -> None:
    # Ground first, so the threshold and the shed floor land on top of it.
    apron(b, DECK, GROUND, margin=4, path=Direction.SOUTH, path_width=3)

    # Shell and porch.
    floor(b, DECK, FLOOR)
    walls(b, SHELL, WALL)
    floor(b, LOFT_DECK, FLOOR, role=Role.SECONDARY)
    walls(b, PORCH, WALL)
    floor(b, PORCH_FLOOR, FLOOR)

    # Plinth first, so every sill stands on it and the ring runs unbroken under the windows.
    plinth(b, SHELL, PLINTH, reserve=PORCH_BAY)

    # Openings.
    doorway(b, INNER_DOOR, FRAME)
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None)
    shutters = FRAME.blocks(Role.ACCENT)[0]
    for hole in SOUTH_WINDOWS:
        framed_opening(b, hole, FRAME, outward=Direction.SOUTH, shutters=shutters)
    framed_opening(b, NORTH_WINDOW, FRAME, outward=Direction.NORTH, shutters=shutters)
    framed_opening(b, EAST_WINDOW, FRAME, outward=Direction.EAST, shutters=shutters)
    for x, y, z in DRIP_AT_GLASS:
        box(b, Region.corners((x, y, z), (x, y, z)), "air")

    # Depth: quoins and east buttresses.
    quoins(b, SHELL, WALL, role=Role.TRIM, reserve=WINDOW_BAYS)
    wall_relief(b, SHELL.face(Direction.EAST), WALL, outward=Direction.EAST, role=Role.TRIM,
                outset=1, pitch=4)

    # Main roof, then the porch gable over its eave, then the gable windows.
    roof = gable_roof(b, SHELL, ROOF, pitch=PITCH, overhang=OVERHANG, ends=WALL)
    roof_trim(b, roof, TRIM)
    porch_roof = gable_roof(b, PORCH, ROOF, pitch=PITCH, overhang=OVERHANG,
                            ridge=Ridge.NORTH_SOUTH, ends=WALL)
    box(b, Region.corners((3, 7, 5), (7, 8, 5)), "air")
    # One spruce field, so the dark oak barge boards, fascia and ridge frame a plain plane
    # instead of a chequerboard.
    field = Region.corners((0, 7, -1), (10, 11, 7))
    replace(b, field, "dark_oak_stairs", "spruce_stairs")
    replace(b, porch_roof, "dark_oak_stairs", "spruce_stairs")
    for hole, outward in LOFT_WINDOWS:
        framed_opening(b, hole, FRAME, outward=outward)

    # Stack on the north wall, fire opening south into the room.
    chimney(b, STACK, STACK_STONE, batter=1, firebox=Direction.SOUTH, hearth=1)
    hearth(b, FIREPLACE, MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate",
                                        trim="dark_oak_slab"), outward=Direction.SOUTH)
    # Take the corbelled drip ring off, so the stack stays three wide to its crown.
    drip = STACK.max.y - 2
    for strip in (Region.corners((6, drip, -3), (6, drip, 1)), Region.corners((10, drip, -3), (10, drip, 1)),
                  Region.corners((7, drip, -3), (9, drip, -3)), Region.corners((7, drip, 1), (9, drip, 1))):
        box(b, strip, "air")

    # Woodshed lean-to on the west gable.
    lean_to(b, SHELL.face(Direction.WEST), MaterialSet.of(ROOF.blocks()[0], secondary="dark_oak_slab"),
            outward=Direction.WEST, depth=2, posts="dark_oak_log", plate=False)
    floor(b, SHED_FLOOR, FLOOR, role=Role.ACCENT)
    for course in WOODPILE:
        box(b, course, "spruce_log[axis=x]")

    # Interior.
    stairwell(b, STAIR, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence")
    furnish(b, Region.corners((1, 1, 3), (3, 2, 4)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.EAST)
    furnish(b, Region.corners((9, 1, 4), (9, 1, 5)),
            MaterialSet.of([("barrel", 2), ("crafting_table", 1)]),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    bed = furnish(b, Region.corners((7, 6, 4), (9, 6, 5)),
                  MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
                  cluster=Cluster.BED, facing=Direction.WEST)
    light_rhythm(b, ROOM, "lantern[hanging=true]", pitch=4)
    stand = next(c for c in bed.cells() if b.get_block(*c).name.endswith("barrel"))
    light(b, (stand.x, stand.y + 1, stand.z), "lantern")
    # The west end of the loft: a table and benches under the gable window, a lamp, a store.
    furnish(b, Region.corners((1, 6, 3), (3, 7, 4)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.EAST)
    light(b, (1, 6, 5), "lantern")
    # A lamp on a post beside the front step.
    place(b, (7, 1, 10), "dark_oak_fence")
    light(b, (7, 2, 10), "lantern")
    place(b, (6, 6, 5), "barrel")

    # Weathering: damp at the wall foot; moss heavy at both eaves and over a north bay.
    weather(b, Region.corners((0, 1, 0), (10, 2, 6)), WALL, chance=0.4, cluster=2,
            find=list(WALL.blocks()), role=Role.SECONDARY)
    weather(b, SHELL, WALL, chance=0.04, cluster=1, find=["cobblestone", "stone_bricks"],
            role=Role.ACCENT)
    roof_blocks = list(ROOF.blocks())
    for z in (-1, 7):
        weather(b, Region.corners((-1, 7, z), (11, 7, z)), ROOF, chance=0.7, cluster=1,
                reshape=True, role=Role.ACCENT, find=roof_blocks)
    for z in (0, 6):
        weather(b, Region.corners((-1, 8, z), (11, 8, z)), ROOF, chance=0.4, cluster=2,
                reshape=True, role=Role.ACCENT, find=roof_blocks)
    # The two valleys where the porch gable meets the main slope.
    for x0, x1 in ((3, 4), (6, 7)):
        weather(b, Region.corners((x0, 7, 5), (x1, 9, 7)), ROOF, chance=0.6, cluster=1,
                reshape=True, role=Role.ACCENT, find=roof_blocks)
    weather(b, porch_roof, ROOF, chance=0.3, cluster=1, reshape=True, role=Role.ACCENT,
            find=roof_blocks)
    # Clean the ageing out of everything above the damp courses, so the wall runs dark and
    # mossy at the foot and clean up to the eaves.
    upper = Region.corners((-3, 3, -3), (11, 14, 9))
    replace(b, upper, "mossy_cobblestone", "cobblestone")
    replace(b, upper, "mossy_stone_bricks", "stone_bricks")
    weather(b, Region.corners((-1, 0, -1), (11, 0, 7)), GROUND, chance=0.5, cluster=2,
            find="grass_block", role=Role.ACCENT)

    # A few plants in the turf.
    for at, plant in (((-2, 1, 9), "poppy"), ((1, 1, 9), "short_grass"), ((9, 1, 9), "fern"),
                      ((12, 1, 8), "dandelion"), ((12, 1, 1), "short_grass"),
                      ((2, 1, 10), "dandelion")):
        place(b, at, plant)
