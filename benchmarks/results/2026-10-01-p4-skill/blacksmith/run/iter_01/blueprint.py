"""A blacksmith's workshop: a stone forge hall with a loft, a big stack on the west gable and an
open forge shed leaning on the east gable."""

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
    pillar,
    place,
    plinth,
    quoins,
    replace,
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

# The lean-to wants stairs then slabs: the roof's stairs over the roof's own ridge slab.
SHED_ROOF = MaterialSet.of(ROOF.blocks(), secondary="dark_oak_slab")
# The forge surround: dark oak jambs and bressummer, a deepslate hearthstone and back.
SURROUND = MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab")

# Regions, in blueprint coordinates. x east, z south.
DECK = Region.sized((0, 0, 0), width=13, height=1, length=9)
SHELL = Region.sized((0, 1, 0), width=13, height=7, length=9)  # walls y1..7, loft knee y6..7
LOFT = Region.corners((7, 5, 1), (11, 5, 7))  # boards over the east end
JOIST = Region.corners((6, 5, 1), (6, 5, 7))  # the loft's open edge
LOFT_RAIL = Region.corners((6, 6, 1), (6, 6, 7))
FLIGHT = Region.corners((6, 1, 1), (10, 5, 1))  # along the north wall, rising east

ROOF_PLAN = RoofPlan.gable(SHELL, pitch=1, overhang=1)
STACK = Region.corners((-2, 0, 3), (1, ROOF_PLAN.ridge_y + 3, 5))  # straddles the west gable
FIREBOX = Region.corners((1, 1, 3), (1, 2, 5))

DOOR_AT = (6, 1, 8)
DOOR_HOLE = Region.corners((6, 1, 8), (6, 2, 8))
DOOR_BAY = Region.corners((5, 1, 8), (7, 3, 8))
SOUTH_WINDOWS = [Region.corners((10, 2, 8), (10, 3, 8))]
HATCH = Region.corners((2, 2, 8), (3, 3, 8))  # the shop hatch by the forge, sill as counter
NORTH_WINDOWS = [Region.corners((3, 2, 0), (3, 3, 0))]
STAIR_WINDOW = Region.corners((9, 2, 0), (9, 3, 0))  # under the loft window, on the sill line
LOFT_WINDOW = Region.corners((12, 6, 4), (12, 7, 4))  # east gable, over the shed roof
SOUTH_LOFT_WINDOW = Region.corners((6, 6, 8), (6, 7, 8))  # knee wall, over the door
NORTH_LOFT_WINDOW = Region.corners((9, 6, 0), (9, 7, 0))  # over the stair head
WINDOW_BAYS = [w.outset(1, z=0) for w in SOUTH_WINDOWS + NORTH_WINDOWS + [HATCH, STAIR_WINDOW]]
# The wall plate under the first roof course, closing the eave pocket.
WALL_PLATES = [Region.corners((1, 8, 0), (11, 8, 0)), Region.corners((1, 8, 8), (11, 8, 8))]
HATCH_FLAP = Region.corners((2, 4, 9), (3, 4, 9))  # the hatch's flap, propped up
DOOR_HOOD = Region.corners((5, 4, 9), (7, 4, 9))

# Dark oak posts standing proud of the long walls, on the plinth, each with a stone foot.
NORTH_POSTS = [Region.corners((x, 2, -1), (x, 7, -1)) for x in (1, 6, 11)]
SOUTH_POSTS = [Region.corners((x, 2, 9), (x, 7, 9)) for x in (1, 4, 8, 12)]
POST_FEET = [Region.corners((x, 1, -2), (x, 1, -2)) for x in (1, 6, 11)] + [
    Region.corners((x, 1, 10), (x, 1, 10)) for x in (1, 4, 8, 12)
]

# The eave courses, where the dark oak runs as one band and the moss lies.
NORTH_EAVE = Region.corners((-1, 8, -1), (13, 8, -1))
SOUTH_EAVE = Region.corners((-1, 8, 9), (13, 8, 9))
# Tie-beam ends over each post, breaking the eave line.
BEAM_ENDS = [Region.corners((x, 8, -2), (x, 8, -2)) for x in (1, 6, 11)] + [
    Region.corners((x, 8, 10), (x, 8, 10)) for x in (1, 4, 8, 12)
]
HOIST_BEAM = Region.corners((13, 8, 4), (14, 8, 4))  # over the loft window, east gable
# Everything above the second course, where the stone stays clean.
UPPER = Region.corners((-4, 3, -2), (16, 20, 10))
# Moss carpet lying on the eave shingles, in clumps.
# Heavier on the damp north slope, a few clumps on the south.
ROOF_MOSS = (
    [(x, 9, -1) for x in (-1, 0, 1, 2, 5, 6, 7, 10, 11, 12)]
    + [(x, 10, 0) for x in (0, 1, 6, 11)]
    + [(x, 9, 9) for x in (2, 3, 7, 8, 11, 12)]
    + [(x, 10, 8) for x in (3, 11)]
)

EAST_FACE = SHELL.face(Direction.EAST)
SHED_FACE = Region.corners((12, 1, 1), (12, 5, 7))
SHED_FLOOR = Region.corners((13, 0, 1), (15, 0, 7))


def build(b: BuildContext) -> None:
    # Mass: flags at grade, stone shell, loft over the east end.
    floor(b, DECK, FLOOR)
    apron(b, DECK, GROUND, margin=3, path=Direction.SOUTH)
    walls(b, SHELL, WALL)
    plinth(b, SHELL, PLINTH, courses=1, reserve=[DOOR_BAY, EAST_FACE, *WINDOW_BAYS])
    quoins(b, SHELL, WALL, role=Role.TRIM)
    floor(b, LOFT, FLOOR, role=Role.SECONDARY)
    beam(b, JOIST, FLOOR, role=Role.TRIM)

    # Roof: timber over stone, stone gable ends, dark oak edges.
    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends=WALL)
    replace(b, roof, "dark_oak_stairs", "spruce_stairs")
    for eave in (NORTH_EAVE, SOUTH_EAVE):
        replace(b, eave, "spruce_stairs", "dark_oak_stairs")
    roof_trim(b, roof, TRIM, fascia=False)
    for plate in WALL_PLATES:
        beam(b, plate, "stripped_dark_oak_log[axis=x]")
    for post in NORTH_POSTS + SOUTH_POSTS:
        pillar(b, post, FRAME)
    for foot in POST_FEET:
        box(b, foot, PLINTH)
    for end in BEAM_ENDS:
        beam(b, end, "stripped_dark_oak_log[axis=z]")
    beam(b, HOIST_BEAM, "stripped_dark_oak_log[axis=x]")

    # Openings.
    door(b, DOOR_AT, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None)
    for hole in SOUTH_WINDOWS:
        framed_opening(b, hole, FRAME, outward=Direction.SOUTH, shutters="dark_oak_trapdoor")
    framed_opening(b, STAIR_WINDOW, FRAME, outward=Direction.NORTH, shutters="dark_oak_trapdoor")
    for hole in NORTH_WINDOWS:
        framed_opening(b, hole, FRAME, outward=Direction.NORTH, shutters="dark_oak_trapdoor")
    framed_opening(b, LOFT_WINDOW, FRAME, outward=Direction.EAST, sill=False,
                   shutters="dark_oak_trapdoor")
    doorway(b, HATCH)
    framed_opening(b, HATCH, FRAME, outward=Direction.SOUTH, glazing=None)
    beam(b, HATCH_FLAP, "dark_oak_trapdoor[facing=south,half=top,open=true]")
    framed_opening(b, NORTH_LOFT_WINDOW, FRAME, outward=Direction.NORTH, sill=False,
                   shutters="dark_oak_trapdoor")
    framed_opening(b, SOUTH_LOFT_WINDOW, FRAME, outward=Direction.SOUTH, sill=False,
                   shutters="dark_oak_trapdoor")
    beam(b, DOOR_HOOD, "dark_oak_stairs[facing=north,half=bottom]")

    # The forge stack and its hearth.
    chimney(b, STACK, WALL, batter=1, firebox=Direction.EAST, hearth=1)
    hearth(b, FIREBOX, SURROUND, outward=Direction.EAST)

    # The open forge shed on the east gable.
    floor(b, SHED_FLOOR, FLOOR)
    lean_to(b, SHED_FACE, SHED_ROOF, outward=Direction.EAST, depth=3, posts=FRAME)

    # Interior: stair to the loft, forge tools, counter, bed, lights.
    stairwell(b, FLIGHT, "spruce_stairs", facing=Direction.EAST, railing=None,
              stringer="spruce_planks")
    beam(b, LOFT_RAIL, "dark_oak_fence")
    place(b, (3, 1, 5), "anvil")
    place(b, (1, 1, 7), "smithing_table")
    place(b, (1, 1, 1), "blast_furnace", facing=Direction.EAST)
    place(b, (2, 1, 1), "water_cauldron")
    place(b, (4, 1, 7), "grindstone")
    furnish(b, Region.corners((11, 1, 2), (11, 2, 6)),
            MaterialSet.of([("barrel", 3), ("crafting_table", 1)], secondary="dark_oak_slab"),
            cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, Region.corners((7, 1, 2), (10, 4, 7)), "lantern[hanging=true]", pitch=3)
    light(b, (4, 1, 1), "lantern")
    furnish(b, Region.corners((10, 6, 5), (11, 6, 6)),
            MaterialSet.of("red_bed", secondary="barrel"),
            cluster=Cluster.BED, facing=Direction.WEST)
    place(b, (11, 6, 3), "barrel")
    light(b, (9, 6, 7), "lantern")
    light(b, (6, 7, 2), "lantern")

    # The shed's working gear.
    place(b, (14, 1, 2), "water_cauldron")
    place(b, (14, 1, 6), "grindstone")
    place(b, (13, 1, 8), "barrel")

    # Ground and ageing.
    weather(b, Region.corners((0, 1, 0), (12, 2, 8)), WALL, chance=0.35, cluster=2,
            find=list(WALL.blocks()), role=Role.SECONDARY)
    replace(b, UPPER, "mossy_cobblestone", "cobblestone")
    replace(b, UPPER, "mossy_stone_bricks", "stone_bricks")
    for at in ROOF_MOSS:
        place(b, at, "moss_carpet")
