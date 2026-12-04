"""A stone well house under a steep timber roof, and a small boarded storage shed beside it."""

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
    door,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    lean_to,
    light,
    pillar,
    place,
    plinth,
    quoins,
    replace,
    roof_trim,
    wall_relief,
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
# The field in spruce alone and its backing in dark oak, so the dark timber reads at the edges only.
ROOF_FIELD = MaterialSet.of("spruce_stairs", secondary="dark_oak_planks", trim=ROOF.blocks(Role.TRIM), accent=ROOF.blocks(Role.ACCENT))
TRIM = STYLE.materials(Part.TRIM)
PLINTH = STYLE.materials(Part.PLINTH)
FLOOR = STYLE.materials(Part.FLOOR)
FRAME = STYLE.materials(Part.FRAME)
GROUND = STYLE.materials(Part.GROUND)

# The shed's boards are the floor table's plank role; its lean-to takes the roof stairs over a slab.
BOARDS = MaterialSet.of([("spruce_planks", 6), ("dark_oak_planks", 1)])
LEAN = MaterialSet.of([("spruce_stairs", 5), ("dark_oak_stairs", 2)], secondary="dark_oak_slab")
SHUTTER = FRAME.blocks(Role.ACCENT)[0]
STONE_WALL = ["cobblestone", "mossy_cobblestone", "andesite", "stone", "stone_bricks"]

PITCH_STEEP = 1
OVERHANG = 1

# The well house: 7 across, 9 deep, ridge north-south, the door in its south gable.
WH_DECK = Region.corners((0, 0, 0), (6, 0, 8))
WH = Region.corners((0, 1, 0), (6, 5, 8))
WH_DOOR = Region.corners((3, 1, 8), (3, 2, 8))
WH_DOOR_BAY = Region.corners((2, 1, 8), (4, 3, 8))
WH_WEST = Region.corners((0, 2, 0), (0, 3, 8))
WH_EAST = Region.corners((6, 2, 0), (6, 3, 8))
WH_NORTH = Region.corners((2, 2, 0), (4, 3, 0))
# One window centred on each long side, so its bay leaves a buttress either side of it.
WH_WINDOW_BAY = 3, 5

# The well inside it: a curb ring, a windlass beam wall to wall, the chain over the water.
CURB = Region.corners((2, 1, 1), (4, 1, 3))
# The water sits in the deck, a course below the curb, on the subsoil.
SHAFT = Region.corners((3, 0, 2), (3, 0, 2))
WELL = (3, 0, 2)
WINDLASS = Region.corners((1, 4, 2), (5, 4, 2))

# The shed: 5 across, 7 deep, set five cells east and two back, a stone course under boards.
SHED_DECK = Region.corners((12, 0, 0), (16, 0, 6))
SHED = Region.corners((12, 1, 0), (16, 5, 6))
SHED_BASE = Region.corners((12, 1, 0), (16, 1, 6))
SHED_BOARDS = Region.corners((12, 2, 0), (16, 5, 6))
SHED_DOOR = Region.corners((14, 1, 6), (14, 2, 6))
SHED_DOOR_BAY = Region.corners((13, 1, 6), (15, 3, 6))
SHED_WEST = Region.corners((12, 2, 1), (12, 3, 5))
SHED_NORTH = Region.corners((13, 2, 0), (15, 3, 0))
SHED_LEAN = Region.corners((16, 1, 1), (16, 5, 5))
LOG_PILE = Region.corners((17, 1, 2), (17, 2, 4))

# The yard: one apron round both, turf between them, a path from each door.
YARD = Region.corners((0, 0, 0), (16, 4, 8))
GAP = Region.corners((7, 0, 0), (11, 0, 8))
SHED_FORE = Region.corners((12, 0, 7), (16, 0, 8))
WH_PATH = Region.corners((2, 0, 9), (4, 0, 10))
SHED_PATH = Region.corners((13, 0, 7), (15, 0, 10))


def fill_roof_void(b: BuildContext, shell: Region, pitch: int) -> None:
    """Pack the space under a roof solid, so the room below has a ceiling and no sealed loft."""
    plan = RoofPlan.gable(shell, pitch=pitch, overhang=OVERHANG)
    top_of_wall = shell.max.y
    for x in range(shell.min.x, shell.max.x + 1):
        skin = plan.skin_y(x, shell.min.z) - 1
        box(b, Region.corners((x, top_of_wall + 1, shell.min.z + 1), (x, skin, shell.max.z - 1)), ROOF,
            role=Role.SECONDARY)


def stone_gables(b: BuildContext, shell: Region, pitch: int) -> None:
    """Build both gable planes in the wall's stone, under one dark board course below the skin."""
    plan = RoofPlan.gable(shell, pitch=pitch, overhang=OVERHANG)
    for z in (shell.min.z, shell.max.z):
        for x in range(shell.min.x, shell.max.x + 1):
            under = plan.skin_y(x, z) - 2
            board = Region.corners((x, under - pitch + 1, z), (x, under, z))
            replace(b, board, STONE_WALL + ["spruce_planks"], "dark_oak_planks")
            if under - pitch > shell.max.y:
                deep = Region.corners((x, shell.max.y + 1, z), (x, under - pitch, z))
                replace(b, deep, ["spruce_planks", "dark_oak_planks"], WALL)


def build(b: BuildContext) -> None:
    # Ground first, so the floors and thresholds written later win.
    apron(b, YARD, GROUND, margin=2)
    floor(b, GAP, GROUND)
    floor(b, SHED_FORE, GROUND)
    floor(b, WH_PATH, GROUND, role=Role.TRIM)
    floor(b, SHED_PATH, GROUND, role=Role.TRIM)

    # Well house shell.
    floor(b, WH_DECK, FLOOR)
    walls(b, WH, WALL)
    plinth(b, WH, PLINTH, reserve=WH_DOOR_BAY)
    quoins(b, WH, WALL, role=Role.TRIM, reserve=WH_DOOR_BAY)
    weather(b, Region.corners((0, 1, 0), (6, 2, 8)), WALL, chance=0.35, cluster=2,
            find=STONE_WALL, role=Role.SECONDARY)
    # Stone buttresses standing two proud, clear of the plinth and the fascia.
    for side in (Direction.WEST, Direction.EAST):
        face = WH.face(side)
        bay = Region.corners((face.min.x, face.min.y, WH_WINDOW_BAY[0]), (face.max.x, face.max.y, WH_WINDOW_BAY[1]))
        wall_relief(b, face, WALL, outward=side, reserve=bay, outset=2)
    wall_relief(b, WH.face(Direction.NORTH), WALL, outward=Direction.NORTH, outset=2)
    door(b, WH_DOOR.min, Direction.SOUTH, "spruce_door")
    framed_opening(b, WH_DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    window_row(b, WH_WEST, FRAME, outward=Direction.WEST, shutters=SHUTTER)
    window_row(b, WH_EAST, FRAME, outward=Direction.EAST, shutters=SHUTTER)
    window_row(b, WH_NORTH, FRAME, outward=Direction.NORTH, margin=0, shutters=SHUTTER)
    fill_roof_void(b, WH, PITCH_STEEP)
    wh_roof = gable_roof(b, WH, ROOF_FIELD, pitch=PITCH_STEEP, overhang=OVERHANG, ends=WALL)
    stone_gables(b, WH, PITCH_STEEP)
    roof_trim(b, wh_roof, TRIM)

    # The well.
    walls(b, CURB, "mossy_cobblestone_wall")
    box(b, SHAFT, "air")
    place(b, WELL, "water_cauldron")
    beam(b, WINDLASS, "stripped_dark_oak_log[axis=x]")
    place(b, (3, 3, 2), "iron_chain")
    light(b, (2, 3, 2), "lantern[hanging=true]")
    light(b, (4, 3, 2), "lantern[hanging=true]")
    place(b, (1, 1, 7), "barrel[facing=up]")
    place(b, (1, 1, 6), "cauldron")
    place(b, (5, 1, 6), "spruce_stairs[facing=east]")
    place(b, (5, 1, 7), "spruce_stairs[facing=east]")

    # Shed shell: stone course, boards over it, dark oak posts at the corners.
    floor(b, SHED_DECK, FLOOR, role=Role.ACCENT)
    walls(b, SHED_BASE, WALL)
    walls(b, SHED_BOARDS, BOARDS)
    fill_roof_void(b, SHED, 1)
    for post in SHED.corners_at():
        pillar(b, post, FRAME)
    plinth(b, SHED, PLINTH, reserve=SHED_DOOR_BAY)
    door(b, SHED_DOOR.min, Direction.SOUTH, "spruce_door")
    framed_opening(b, SHED_DOOR, FRAME, outward=Direction.SOUTH, glazing=None)
    window_row(b, SHED_WEST, FRAME, outward=Direction.WEST, shutters=SHUTTER)
    window_row(b, SHED_NORTH, FRAME, outward=Direction.NORTH, margin=0, shutters=SHUTTER)
    shed_roof = gable_roof(b, SHED, ROOF_FIELD, pitch=1, overhang=OVERHANG, ends=WALL)
    stone_gables(b, SHED, 1)
    roof_trim(b, shed_roof, TRIM)
    lean_to(b, SHED_LEAN, LEAN, outward=Direction.EAST, depth=2, posts=FRAME, plate=False)
    beam(b, LOG_PILE, "spruce_log[axis=z]")

    # Shed contents.
    furnish(b, Region.corners((13, 1, 1), (15, 2, 1)),
            MaterialSet.of([("barrel", 2), ("crafting_table", 1)], secondary="spruce_slab"),
            cluster=Cluster.COUNTER, facing=Direction.SOUTH)
    place(b, (15, 1, 4), "hay_block")
    place(b, (15, 1, 5), "hay_block")
    place(b, (15, 2, 5), "hay_block")
    place(b, (13, 1, 5), "composter")
    light(b, (14, 5, 3), "lantern[hanging=true]")

    # Ageing last: moss clumped at the eaves, damp at the wall foot.
    for roof in (wh_roof, shed_roof):
        eave = Region.corners((roof.min.x, roof.min.y, roof.min.z), (roof.max.x, roof.min.y, roof.max.z))
        weather(b, eave, ROOF, chance=0.25, cluster=1, find="spruce_stairs",
                role=Role.ACCENT, reshape=True)
    weather(b, Region.corners((-2, 0, -2), (18, 0, 10)), GROUND, chance=0.25, cluster=2,
            find="grass_block", role=Role.ACCENT)
