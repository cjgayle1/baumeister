"""A village smithy: stone forge room with a loft over it, a big stack on the east gable, and an
open timber lean-to on the south front where the smith works in the yard."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    apron,
    beam,
    box,
    chimney,
    dormer,
    door,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    lean_to,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    replace,
    RoofPlan,
    quoins,
    Role,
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
# The lean-to wants stairs uphill and a slab downhill: the roof's stairs and the trim's slab.
# Spruce is the roof's field; dark oak outlines it (barge boards, fascia, ridge), never patches.
ROOF_FIELD = MaterialSet.of("spruce_stairs", secondary=[("spruce_planks", 3), ("dark_oak_planks", 1)],
                            trim="dark_oak_slab", accent="moss_block")
# The stack: the wall's body without its mossy share, lined with the wall's secondary; the drip
# is the plinth's slab and the pot its dark stone, so the cap is thin and darker, not a collar.
STACK_SET = MaterialSet.of([("cobblestone", 10), ("andesite", 3), ("stone", 2), ("stone_bricks", 2)],
                           secondary=[("mossy_cobblestone", 3), ("cobbled_deepslate", 2), ("tuff", 1)],
                           trim="cobbled_deepslate_slab", accent="cobbled_deepslate")
LEAN = MaterialSet.of([("spruce_stairs", 5), ("dark_oak_stairs", 2)], secondary="dark_oak_slab")

# Regions, build space starts at the deck's north-west corner.
FOOT = Region.sized((0, 0, 0), width=11, height=1, length=7)
SHELL = Region.sized((0, 1, 0), width=11, height=8, length=7)
FORGE = Region.corners((1, 1, 1), (9, 4, 5))  # ground room
LOFT_DECK = Region.corners((1, 5, 1), (9, 5, 5))
LOFT = Region.corners((1, 6, 1), (9, 8, 5))
STACK = Region.corners((10, 0, 2), (12, 16, 4))  # built into the east wall, pot 3 over the ridge
DOOR_AT = (5, 1, 6)
DOOR_BAY = Region.corners((4, 1, 6), (6, 3, 6))
LEAN_FACE = Region.corners((2, 1, 6), (8, 5, 6))
YARD = Region.corners((0, 0, 7), (10, 0, 9))
FLIGHT = Region.corners((2, 1, 1), (6, 5, 1))  # along the north wall, rising east


def build(b: BuildContext) -> None:
    # Mass
    floor(b, FOOT, FLOOR)
    walls(b, SHELL, WALL)
    # Timber floor-line band where the loft deck meets the wall.
    beam(b, Region.corners((0, 5, 0), (10, 5, 0)), "stripped_dark_oak_log[axis=x]")
    beam(b, Region.corners((0, 5, 6), (10, 5, 6)), "stripped_dark_oak_log[axis=x]")
    beam(b, Region.corners((0, 5, 1), (0, 5, 5)), "stripped_dark_oak_log[axis=z]")
    beam(b, Region.corners((10, 5, 1), (10, 5, 5)), "stripped_dark_oak_log[axis=z]")
    floor(b, LOFT_DECK, FLOOR, role=Role.SECONDARY)
    quoins(b, SHELL, WALL, role=Role.TRIM)

    # Openings
    for y0 in (2, 6):
        window_row(b, Region.corners((0, y0, 0), (10, y0 + 1, 0)), FRAME,
                   outward=Direction.NORTH, shutters="dark_oak_trapdoor")
        window_row(b, Region.corners((0, y0, 0), (0, y0 + 1, 6)), FRAME,
                   outward=Direction.WEST, shutters="dark_oak_trapdoor")
    window_row(b, Region.corners((0, 6, 6), (10, 7, 6)), FRAME, outward=Direction.SOUTH,
               shutters="dark_oak_trapdoor")
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, Region.corners((5, 1, 6), (5, 2, 6)), FRAME, outward=Direction.SOUTH,
                   glazing=None)

    plinth(b, SHELL, PLINTH, courses=1, reserve=DOOR_BAY)
    # A buttress between the north windows, clearing the plinth by one.
    pillar(b, Region.corners((5, 1, -1), (5, 6, -1)), WALL)
    pillar(b, Region.corners((5, 1, -2), (5, 3, -2)), PLINTH)
    # Fuel stacked against the west gable, under the lean-to below.
    beam(b, Region.corners((-2, 1, 2), (-2, 2, 4)), "dark_oak_log[axis=z]")
    stairwell(b, FLIGHT, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence")

    # Roof
    roof = gable_roof(b, SHELL, ROOF_FIELD, pitch=1, overhang=1, ends=WALL)
    plan = RoofPlan.gable(SHELL, pitch=1, overhang=1)
    # Wall dormers, no overhang so they stay under the ridge; staggered so they never cross.
    for x0, z, out in ((7, 0, Direction.NORTH), (4, 6, Direction.SOUTH)):
        y = plan.skin_y(x0 + 1, z) + 1
        dormer(b, Region.corners((x0, y, z), (x0 + 2, y, z)), ROOF_FIELD, outward=out, walls=FRAME,
               overhang=0)
    roof_trim(b, roof, TRIM)
    # Ageing belongs low: clean the stone from the loft floor up, gables and dormers included.
    upper = Region.corners((0, 5, 0), (10, plan.ridge_y, 6))
    replace(b, upper, "mossy_cobblestone", "cobblestone")
    replace(b, upper, "mossy_stone_bricks", "stone_bricks")

    # Ground before the stack, so its batter lands on turf
    apron(b, FOOT, GROUND, margin=4, path=Direction.SOUTH, path_width=3)
    floor(b, YARD, FLOOR)
    lean_to(b, LEAN_FACE, LEAN, outward=Direction.SOUTH, depth=3, posts="dark_oak_log")

    stack = chimney(b, STACK, STACK_SET, batter=1, firebox=Direction.WEST, hearth=1)
    # Take the drip's brim back to the shaft, so the stack ends in its dark pot, not a hat.
    drip_y = STACK.max.y - 2
    for ring in (Region.corners((9, drip_y, 1), (13, drip_y, 1)), Region.corners((9, drip_y, 5), (13, drip_y, 5)),
                 Region.corners((9, drip_y, 2), (9, drip_y, 4)), Region.corners((13, drip_y, 2), (13, drip_y, 4))):
        box(b, ring, "air")

    # The forge room
    place(b, (8, 1, 1), "blast_furnace", facing=Direction.SOUTH)
    place(b, (8, 1, 3), "anvil", facing=Direction.EAST)
    place(b, (8, 1, 5), "water_cauldron")
    furnish(b, Region.corners((1, 1, 2), (1, 2, 4)),
            MaterialSet.of(["barrel", "smithing_table", "crafting_table"], secondary="dark_oak_slab"),
            cluster=Cluster.COUNTER, facing=Direction.EAST)
    light_rhythm(b, FORGE, "lantern[hanging=true]", pitch=4)

    # The loft
    furnish(b, Region.corners((1, 6, 4), (3, 6, 5)),
            MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet"),
            cluster=Cluster.BED, facing=Direction.EAST)
    furnish(b, Region.corners((6, 6, 4), (8, 7, 5)),
            MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
            cluster=Cluster.TABLE, facing=Direction.WEST)
    light_rhythm(b, LOFT, "wall_torch", pitch=4)

    # The yard under the lean-to
    place(b, (3, 1, 8), "anvil", facing=Direction.SOUTH)
    place(b, (7, 1, 8), "grindstone[face=floor]", facing=Direction.EAST)
    place(b, (8, 1, 7), "water_cauldron")

    # Age: damp at the wall foot, moss where the eaves drip
    weather(b, Region.corners((0, 1, 0), (10, 2, 6)), WALL, chance=0.35, cluster=2,
            find=list(WALL.blocks()), role=Role.SECONDARY)
    # Moss in two bays of the eave course, clear of the corners, where the rain runs off.
    for strip in (Region.corners((1, plan.eave_y, -1), (3, plan.eave_y, -1)),
                  Region.corners((7, plan.eave_y, 7), (8, plan.eave_y, 7))):
        weather(b, strip, ROOF, chance=1.0, cluster=0, reshape=True, role=Role.ACCENT)
    # Damp ground where the north eave and the west gable drip.
    for strip in (Region.corners((-3, 0, -3), (12, 0, -2)), Region.corners((-3, 0, -1), (-2, 0, 7))):
        weather(b, strip, GROUND, chance=0.4, cluster=2, find="grass_block", role=Role.ACCENT)
