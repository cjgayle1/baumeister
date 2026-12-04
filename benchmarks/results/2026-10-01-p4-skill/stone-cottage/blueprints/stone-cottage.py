"""A stone cottage with a mossy roof: one flagged hall and a boarded loft under a single timber
gable heavy with moss, a gabled entry wing a bay off-centre on the south front, a stack on the north
wall over the hall hearth, a back door on the east and a woodshed lean-to on the west gable."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    Role,
    apron,
    beam,
    chimney,
    door,
    dormer,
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

FIRE = MaterialSet.of("dark_oak_log", secondary="cobbled_deepslate", trim="dark_oak_slab")
TABLE = MaterialSet.of("spruce_slab", secondary="spruce_fence", trim="spruce_stairs")
COUNTER = MaterialSet.of([("barrel", 2), ("crafting_table", 1), ("smoker", 1)], secondary="spruce_slab")
STORE = MaterialSet.of("barrel", secondary="spruce_slab")
# The lean-to skin: the roof table's stairs over its slab ridge block, which a half-pitch needs.
LEAN = MaterialSet.of([("spruce_stairs", 5), ("dark_oak_stairs", 2)], secondary="dark_oak_slab")
BED = MaterialSet.of("red_bed", secondary="barrel", trim="brown_carpet")

# 13 x 7, long side east-west; walls y=1..6, a deck of flags at y=0, the loft deck at y=5.
DECK = Region.sized((0, 0, 0), width=13, height=1, length=7)
SHELL = Region.sized((0, 1, 0), width=13, height=6, length=7)
HALL = Region.corners((1, 1, 1), (11, 4, 5))
LOFT_DECK = Region.corners((1, 5, 1), (11, 5, 5))
# The plot: the house and its entry wing, so the turf runs around both.
PLOT = Region.corners((0, 0, 0), (12, 0, 10))

# The entry wing: 5 x 4 in front of the south wall, a bay west of centre so the stack behind
# it is not on its axis; lower than the house, its own gable N-S.
WING = Region.corners((3, 1, 7), (7, 4, 10))
WING_DECK = Region.corners((3, 0, 7), (7, 0, 10))
WING_BAY = Region.corners((2, 1, 6), (8, 2, 6))
DOOR = (5, 1, 10)
DOOR_HOLE = Region.corners((5, 1, 10), (5, 2, 10))
DOOR_BAY = Region.corners((4, 1, 10), (6, 3, 10))
# The way through: a framed doorway in the house wall, a plain hole in the wing's wall behind it.
PASSAGE = Region.corners((5, 1, 6), (5, 2, 6))
PASSAGE_BACK = Region.corners((5, 1, 7), (5, 2, 7))

BACK_DOOR = (12, 1, 2)
BACK_HOLE = Region.corners((12, 1, 2), (12, 2, 2))
BACK_BAY = Region.corners((12, 1, 1), (12, 3, 3))

WINDOWS = [(Region.corners((1, 3, 6), (1, 4, 6)), Direction.SOUTH),
           (Region.corners((10, 3, 6), (10, 4, 6)), Direction.SOUTH),
           (Region.corners((2, 3, 0), (2, 4, 0)), Direction.NORTH),
           (Region.corners((10, 3, 0), (10, 4, 0)), Direction.NORTH)]
GABLE_WINDOWS = [(Region.corners((12, 7, 3), (12, 8, 3)), Direction.EAST),
                 (Region.corners((0, 7, 3), (0, 8, 3)), Direction.WEST)]

# The stack stands two proud of the north wall, its firebox opening through it into the hall.
# A dormer on the south slope over the loft bed, its face in the overhang plane.
SOUTH_DORMER = Region.corners((10, 8, 7), (12, 9, 7))
STACK = Region.corners((6, 0, -2), (8, 13, 0))
FIREPLACE = Region.corners((6, 1, 0), (8, 2, 0))
FLIGHT = Region.corners((2, 1, 1), (6, 5, 1))
WOODSHED = Region.corners((0, 1, 1), (0, 6, 5))
WOODPILE = Region.corners((-1, 1, 2), (-1, 2, 4))
# The floor line, a timber beam standing proud of both long walls where nothing else stands.
FLOOR_LINE = [Region.corners((0, 5, -1), (5, 5, -1)), Region.corners((9, 5, -1), (12, 5, -1)),
              Region.corners((0, 5, 7), (1, 5, 7)), Region.corners((9, 5, 7), (12, 5, 7))]


def build(b: BuildContext) -> None:
    apron(b, PLOT, GROUND, margin=2, path=Direction.SOUTH, path_width=3)
    floor(b, DECK, FLOOR)
    floor(b, WING_DECK, FLOOR)
    floor(b, Region.corners((0, 0, 7), (2, 0, 10)), GROUND)
    floor(b, Region.corners((8, 0, 7), (12, 0, 10)), GROUND)

    # The wing first, so the house's walls and roof are written over where the two meet.
    walls(b, WING, WALL)
    quoins(b, WING, WALL, role=Role.TRIM, reserve=DOOR_BAY)
    plinth(b, WING, PLINTH, courses=1, reserve=DOOR_BAY)
    wing_roof = gable_roof(b, WING, ROOF, pitch=1, overhang=1, ridge=Ridge.NORTH_SOUTH, ends=WALL)
    roof_trim(b, wing_roof, TRIM)

    walls(b, SHELL, WALL)
    quoins(b, SHELL, WALL, role=Role.TRIM, reserve=BACK_BAY)
    plinth(b, SHELL, PLINTH, courses=1, reserve=[WING_BAY, BACK_BAY])
    doorway(b, PASSAGE, FRAME)
    doorway(b, PASSAGE_BACK)

    door(b, DOOR, Direction.SOUTH, "spruce_door")
    framed_opening(b, DOOR_HOLE, FRAME, outward=Direction.SOUTH, glazing=None)
    door(b, BACK_DOOR, Direction.EAST, "spruce_door")
    framed_opening(b, BACK_HOLE, FRAME, outward=Direction.EAST, glazing=None)
    shutters = FRAME.blocks(Role.ACCENT)[0]
    for hole, outward in WINDOWS:
        framed_opening(b, hole, FRAME, outward=outward, shutters=shutters)
    for line in FLOOR_LINE:
        beam(b, line, FRAME, role=Role.TRIM)

    floor(b, LOFT_DECK, FLOOR, role=Role.SECONDARY)

    roof = gable_roof(b, SHELL, ROOF, pitch=1, overhang=1, ends=WALL)
    roof_trim(b, roof, TRIM)
    for hole, outward in GABLE_WINDOWS:
        framed_opening(b, hole, FRAME, outward=outward, shutters=shutters)
    dormer(b, SOUTH_DORMER, ROOF, outward=Direction.SOUTH, walls=FRAME)

    chimney(b, STACK, WALL, batter=1, firebox=Direction.SOUTH, hearth=1)
    hearth(b, FIREPLACE, FIRE, outward=Direction.SOUTH)
    lean_to(b, WOODSHED, LEAN, outward=Direction.WEST, depth=2, posts=FRAME, plate=False)
    beam(b, WOODPILE, "spruce_log[axis=x]")

    stairwell(b, FLIGHT, "spruce_stairs", facing=Direction.EAST, railing="dark_oak_fence")
    furnish(b, Region.corners((9, 1, 4), (11, 2, 5)), TABLE, cluster=Cluster.TABLE, facing=Direction.WEST)
    furnish(b, Region.corners((10, 1, 1), (11, 2, 1)), COUNTER, cluster=Cluster.COUNTER, facing=Direction.SOUTH)
    furnish(b, Region.corners((1, 1, 3), (1, 2, 5)), COUNTER, cluster=Cluster.COUNTER, facing=Direction.EAST)
    furnish(b, Region.corners((9, 6, 4), (11, 6, 5)), BED, cluster=Cluster.BED, facing=Direction.WEST)
    furnish(b, Region.corners((1, 6, 4), (3, 7, 5)), TABLE, cluster=Cluster.TABLE, facing=Direction.EAST)
    furnish(b, Region.corners((11, 6, 1), (11, 7, 2)), STORE, cluster=Cluster.COUNTER, facing=Direction.WEST)
    light_rhythm(b, HALL, "lantern[hanging=true]", pitch=4)
    for at in [(1, 6, 1), (8, 6, 3)]:
        light(b, at, "lantern")
    light(b, (4, 3, 9), "wall_torch", facing=Direction.EAST)
    # A post and lantern beside the back door.
    place(b, (13, 1, 4), STYLE.materials(Part.TRIM).blocks(Role.ACCENT)[0])
    light(b, (13, 2, 4), "lantern")

    # Damp at the foot, cracks in the joints, moss heavy at the eaves and thinning up the slope.
    stone = ["cobblestone", "andesite", "stone", "stone_bricks"]
    weather(b, Region.corners((0, 1, 0), (12, 2, 10)), WALL, chance=0.4, cluster=2, find=stone,
            role=Role.SECONDARY)
    weather(b, SHELL, WALL, chance=0.05, cluster=0, find="stone_bricks", role=Role.ACCENT)
    skin = ["spruce_stairs", "dark_oak_stairs"]
    eaves = roof.min.y
    weather(b, Region.corners((-1, eaves, roof.min.z), (13, eaves + 2, roof.max.z)), ROOF,
            chance=0.75, cluster=2, find=skin, reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((0, eaves + 2, roof.min.z), (12, roof.max.y, roof.max.z)), ROOF,
            chance=0.15, cluster=2, find=skin, reshape=True, role=Role.ACCENT)
    weather(b, Region.corners((3, wing_roof.min.y, 7), (7, wing_roof.max.y, wing_roof.max.z)), ROOF,
            chance=0.4, cluster=2, find=skin, reshape=True, role=Role.ACCENT)

    # The damp band: podzol, rooted dirt and moss in clumps in the turf at the wall foot.
    weather(b, Region.corners((-2, 0, -2), (14, 0, 8)), GROUND, chance=0.35, cluster=2,
            find="grass_block", role=Role.ACCENT)

    for at, plant in [((1, 1, 9), "fern"), ((0, 1, 10), "poppy"), ((11, 1, 9), "short_grass"),
                      ((2, 1, -2), "dandelion"), ((-2, 1, 7), "fern")]:
        place(b, at, plant)
