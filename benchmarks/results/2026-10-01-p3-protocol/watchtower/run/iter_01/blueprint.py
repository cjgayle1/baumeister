"""A stone watchtower: a battered stone-brick shaft wound by a newel spiral stair,
carrying a corbelled timber lookout under a slate hip roof."""

from baumeister.api import (
    HORIZONTAL,
    Direction,
    MaterialSet,
    Region,
    RoofPlan,
    apron,
    beam,
    box,
    ceiling,
    door,
    floor,
    framed_opening,
    hip_roof,
    light,
    light_rhythm,
    pillar,
    place,
    plinth,
    quoins,
    roof_trim,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

N, E, S, W = Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST

STONE = MaterialSet.of(
    [("stone_bricks", 6), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 1)],
)
DRESSED = MaterialSet.of("polished_andesite", secondary="stone_brick_slab")
BASE = MaterialSet.of(
    [("cobblestone", 3), ("mossy_cobblestone", 1)], trim="stone_brick_slab"
)
TIMBER = "stripped_spruce_log"
DECK_WOOD = "spruce_planks"
ROOF = MaterialSet.of("deepslate_tile_stairs", trim="deepslate_tile_slab")
STEP = "spruce_stairs"
GROUND = MaterialSet.of(
    [("grass_block", 5), ("coarse_dirt", 1)], secondary="dirt", trim="gravel"
)

# The deck the stair arrives in, and the shaft that carries it.
DECK_Y = 17
SHAFT = Region.corners((0, 1, 0), (6, DECK_Y - 1, 6))
FOOT = Region.corners((0, 0, 0), (6, 0, 6))
CORE = (3, 3)

# The lookout: a 9x9 timber room corbelled one cell out over the shaft.
LOOK = Region.corners((-1, DECK_Y + 1, -1), (7, DECK_Y + 4, 7))
LOOK_DECK = Region.corners((-1, DECK_Y, -1), (7, DECK_Y, 7))

# The spiral: eight treads a turn round the newel, each a wedge of three cells
# (one against the newel, two against the wall), clockwise from the north.
# Interior offsets 0..4 map to world 1..5.
WEDGES = {
    "N": [(2, 1), (2, 0), (3, 0)],
    "NE": [(3, 1), (4, 0), (4, 1)],
    "E": [(3, 2), (4, 2), (4, 3)],
    "SE": [(3, 3), (4, 4), (3, 4)],
    "S": [(2, 3), (2, 4), (1, 4)],
    "SW": [(1, 3), (0, 4), (0, 3)],
    "W": [(1, 2), (0, 2), (0, 1)],
    "NW": [(1, 1), (0, 0), (1, 0)],
}
ORDER = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
# The way a climber travels across each wedge, which is the way its treads rise.
TRAVEL = {"N": E, "NE": S, "E": S, "SE": W, "S": W, "SW": N, "W": N, "NW": E}
START = ORDER.index("SW")


def tread(k: int) -> tuple[str, int]:
    """The wedge the k-th tread stands in, and its course."""
    return ORDER[(START + k) % 8], k + 1


def world(cell: tuple[int, int]) -> tuple[int, int]:
    return cell[0] + 1, cell[1] + 1


def spiral(b: BuildContext) -> None:
    """The newel and the treads wound round it, soffited underneath."""
    pillar(b, Region.corners((CORE[0], 1, CORE[1]), (CORE[0], DECK_Y - 1, CORE[1])), TIMBER)
    for k in range(DECK_Y):
        wedge, y = tread(k)
        facing = TRAVEL[wedge]
        for cell in WEDGES[wedge]:
            x, z = world(cell)
            place(b, (x, y, z), f"{STEP}[half=bottom]", facing=facing)
            # An upturned stair under each tread closes the soffit, once it is
            # clear of the heads of people walking on the ground floor.
            if y >= 4:
                place(b, (x, y - 1, z), f"{STEP}[half=top]", facing=facing.opposite)


def shaft(b: BuildContext) -> None:
    floor(b, FOOT, "polished_andesite")
    walls(b, SHAFT, STONE)
    quoins(b, SHAFT, DRESSED, reserve=[DOOR_BAY])
    plinth(b, SHAFT, BASE, courses=1, reserve=[DOOR_BAY])

    # Buttresses at the middle of the three blind faces, clearing the plinth
    # by one and weathered back to the wall with a stair.
    for side in (N, E, W):
        dx, _, dz = side.step
        for out, top in ((1, 4), (2, 2)):
            x, z = 3 + dx * (3 + out), 3 + dz * (3 + out)
            pillar(b, Region.corners((x, 1, z), (x, top, z)), BASE)
            place(b, (x, top + 1, z), f"stone_brick_stairs[half=bottom]", facing=side.opposite)

    # A string course at mid-height, upturned stairs standing a cell proud.
    band_y = 9
    for side, run in (
        (N, Region.corners((0, band_y, -1), (6, band_y, -1))),
        (S, Region.corners((0, band_y, 7), (6, band_y, 7))),
        (W, Region.corners((-1, band_y, 0), (-1, band_y, 6))),
        (E, Region.corners((7, band_y, 0), (7, band_y, 6))),
    ):
        beam(b, run, f"stone_brick_stairs[half=top,facing={side.opposite}]")

    # Corbels under the lookout deck, stepping the room out over the shaft.
    cy = DECK_Y - 1
    for side, run in (
        (N, Region.corners((-1, cy, -1), (7, cy, -1))),
        (S, Region.corners((-1, cy, 7), (7, cy, 7))),
        (W, Region.corners((-1, cy, 0), (-1, cy, 6))),
        (E, Region.corners((7, cy, 0), (7, cy, 6))),
    ):
        beam(b, run, f"stone_brick_stairs[half=top,facing={side.opposite}]")

    # The door in the south wall, dressed with a threshold step.
    door(b, (3, 1, 6), S, "spruce_door")
    framed_opening(b, DOOR_HOLE, DRESSED, outward=S, glazing=None)

    # Slits that follow the stair round: each sits two courses over the tread
    # inside it, so it is at eye height for someone climbing past.
    for (x, y, z), out in (
        ((3, 6, 0), N),
        ((3, 14, 0), N),
        ((6, 8, 3), E),
        ((3, 10, 6), S),
        ((0, 4, 3), W),
        ((0, 12, 3), W),
    ):
        hole = Region.corners((x, y, z), (x, y + 1, z))
        framed_opening(b, hole, DRESSED, outward=out, shutters=None)


DOOR_HOLE = Region.corners((3, 1, 6), (3, 2, 6))
DOOR_BAY = Region.corners((2, 1, 6), (4, 3, 6))


def lookout(b: BuildContext) -> None:
    floor(b, LOOK_DECK, DECK_WOOD)
    # The stairhead: the deck is open over the two treads below the top one.
    for k in (DECK_Y - 2, DECK_Y - 3):
        wedge, _ = tread(k)
        for cell in WEDGES[wedge]:
            x, z = world(cell)
            box(b, Region.corners((x, DECK_Y, z), (x, DECK_Y, z)), "air")
    # The top tread lands in the deck course.
    wedge, y = tread(DECK_Y - 1)
    for cell in WEDGES[wedge]:
        x, z = world(cell)
        place(b, (x, y, z), f"{STEP}[half=bottom]", facing=TRAVEL[wedge])

    # Posts at the corners and mid-sides, a parapet and a head beam.
    xs = (-1, 3, 7)
    for x in xs:
        for z in xs:
            if (x, z) == (3, 3):
                continue
            pillar(b, Region.corners((x, LOOK.min.y, z), (x, LOOK.max.y, z)), TIMBER)
    walls(b, LOOK.face(Direction.DOWN), "spruce_fence")
    # The mid-side posts stand a cell proud of the deck on their own corbels,
    # so each side of the lookout reads as two bays.
    for side in HORIZONTAL:
        dx, _, dz = side.step
        x, z = 3 + dx * 5, 3 + dz * 5
        place(b, (x, DECK_Y - 1, z), "stone_brick_stairs[half=top]", facing=side.opposite)
        pillar(b, Region.corners((x, DECK_Y, z), (x, LOOK.max.y, z)), TIMBER)
    walls(b, LOOK.face(Direction.UP), TIMBER)
    ceiling(b, LOOK.inset(1, y=0), DECK_WOOD)

    roof = hip_roof(b, LOOK, ROOF, pitch=1, overhang=1)
    # Pack the hip solid under its skin, course by course, so every ring of
    # it bears on the one below rather than touching it at an edge.
    plan = roof.inset(1, y=0)
    y = roof.min.y
    while plan.width > 0 and plan.length > 0:
        box(b, Region.corners((plan.min.x, y, plan.min.z), (plan.max.x, y, plan.max.z)), DECK_WOOD)
        if plan.width <= 2 or plan.length <= 2:
            break
        plan = plan.inset(1, y=0)
        y += 1
    roof_trim(b, roof, MaterialSet.of("deepslate_tile_stairs", secondary="spruce_slab", trim="deepslate_tile_slab"), verge=False)

    # A beacon on a short mast at the peak.
    peak = RoofPlan.hip(LOOK, pitch=1, overhang=1).ridge_y
    place(b, (3, peak + 1, 3), "spruce_fence")
    light(b, (3, peak + 2, 3), "lantern")

    # Rail round the stairhead.
    for x, z in ((5, 4), (4, 3), (3, 3)):
        place(b, (x, DECK_Y + 1, z), "spruce_fence")


def lights(b: BuildContext) -> None:
    # Torches up the shaft, on the wall a few courses over the tread below.
    for (x, y, z), facing in (
        ((5, 3, 5), N),
        ((1, 5, 2), E),
        ((4, 7, 1), S),
        ((5, 9, 4), W),
        ((2, 11, 5), N),
        ((1, 13, 2), E),
    ):
        light(b, (x, y, z), "wall_torch", facing=facing)
    light_rhythm(b, Region.corners((0, DECK_Y + 1, 0), (6, DECK_Y + 3, 6)), "lantern[hanging=true]", pitch=4, margin=1)


def guardroom(b: BuildContext) -> None:
    # Stores in the dead-end corner the stair leaves free at the foot.
    place(b, (5, 1, 1), "barrel[facing=up]")
    place(b, (5, 1, 2), "barrel[facing=west]")
    place(b, (4, 1, 1), "fletching_table")


def build(b: BuildContext) -> None:
    apron(b, FOOT.moved(y=0), GROUND, margin=3, path=S, path_width=3)
    shaft(b)
    spiral(b)
    lookout(b)
    lights(b)
    guardroom(b)
    weather(b, SHAFT.outset(1, y=0), "mossy_stone_bricks", chance=0.15, cluster=1,
            find="stone_bricks")
