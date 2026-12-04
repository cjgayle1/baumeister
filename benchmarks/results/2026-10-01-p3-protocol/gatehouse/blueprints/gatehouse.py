"""A twin-towered stone gatehouse: an arched passage under a timber-framed gallery
that links the two towers, with crenellated wall-walks running out on either side."""

from baumeister.api import (
    Cluster,
    Direction,
    MaterialSet,
    Region,
    Ridge,
    RoofPlan,
    pillar,
    apron,
    box,
    door,
    doorway,
    floor,
    framed_opening,
    furnish,
    gable_roof,
    hip_roof,
    light,
    place,
    roof_trim,
    stairwell,
    wall_relief,
    walls,
    weather,
)
from baumeister.blueprint import BuildContext

API_VERSION = 1

# ---- palette -------------------------------------------------------------
STONE = MaterialSet.of(
    [("stone_bricks", 8), ("cracked_stone_bricks", 1), ("mossy_stone_bricks", 1)],
)
DRESSING = MaterialSet.of("polished_andesite", secondary="stone_brick_slab")
RELIEF = MaterialSet.of([("stone_bricks", 3), ("andesite", 1)])
ROOF = MaterialSet.of("deepslate_tile_stairs", secondary="deepslate_tile_slab", trim="deepslate_tiles")
TIMBER = MaterialSet.of("spruce_log", secondary="spruce_slab")
PLASTER = "calcite"
DECK = "spruce_planks"
GROUND_FLOOR = [("cobblestone", 3), ("andesite", 1)]
SETT = [("cobblestone", 3), ("gravel", 1)]
GROUND = MaterialSet.of(
    [("grass_block", 5), ("coarse_dirt", 1)], secondary="dirt", trim=[("gravel", 2), ("cobblestone", 1)]
)

# ---- layout --------------------------------------------------------------
TOWER_W = 9  # each tower x0..8 (west) and x16..24 (east), z0..8
GATE_X0, GATE_X1 = 9, 15  # gate block between the towers
GATE_Z0, GATE_Z1 = 1, 7  # recessed one cell behind the tower fronts
WALL_TOP = 14
DECK2, DECK3 = 5, 10
CURTAIN_LEN = 7

FOOTPRINT = Region.corners((-CURTAIN_LEN, 0, 0), (24 + CURTAIN_LEN, WALL_TOP, 8))


class Tower:
    """Coordinates of one tower, mirrored so the gate side is always dx = 8."""

    def __init__(self, x0: int, west: bool):
        self.x0 = x0
        self.west = west

    def x(self, dx: int) -> int:
        return self.x0 + dx if self.west else self.x0 + 8 - dx

    def out(self) -> Direction:  # the side facing away from the gate
        return Direction.WEST if self.west else Direction.EAST

    def inn(self) -> Direction:  # the side facing the gate
        return Direction.EAST if self.west else Direction.WEST

    def region(self, dx0, y0, z0, dx1, y1, z1) -> Region:
        return Region.corners((self.x(dx0), y0, z0), (self.x(dx1), y1, z1))


def gate_and_gallery(b: BuildContext) -> None:
    # passage floor, running out past the tower fronts
    floor(b, Region.corners((GATE_X0, 0, 0), (GATE_X1, 0, 8)), SETT)
    # arched screen walls front and back
    for z in (GATE_Z0, GATE_Z1):
        box(b, Region.corners((GATE_X0, 1, z), (GATE_X1, 4, z)), STONE)
        doorway(b, Region.corners((11, 1, z), (13, 4, z)))
        place(b, (11, 4, z), "stone_brick_stairs[facing=west,half=top]")
        place(b, (13, 4, z), "stone_brick_stairs[facing=east,half=top]")
    # gallery deck = passage vault
    floor(b, Region.corners((GATE_X0, DECK2, GATE_Z0), (GATE_X1, DECK2, GATE_Z1)), DECK)
    # half-timbered gallery faces, plaster panels between log framing
    for z, outward in ((GATE_Z0, Direction.NORTH), (GATE_Z1, Direction.SOUTH)):
        box(b, Region.corners((GATE_X0, 6, z), (GATE_X1, 9, z)), PLASTER)
        for hole_x in (10, 13):
            framed_opening(
                b,
                Region.corners((hole_x, 7, z), (hole_x + 1, 8, z)),
                TIMBER,
                outward=outward,
                shutters="spruce_trapdoor",
                sill=False,
            )
        for px in (GATE_X0, GATE_X1):
            box(b, Region.corners((px, 6, z), (px, 9, z)), "spruce_log")
    gallery = Region.corners((GATE_X0, 6, GATE_Z0), (GATE_X1, 9, GATE_Z1))
    roof = gable_roof(b, gallery, ROOF, ridge=Ridge.EAST_WEST, ends=PLASTER)
    roof_trim(b, roof, ROOF, verge=False, fascia=False)
    # the inner gate's two leaves, standing open into the bailey
    for x in (11, 13):
        door(b, (x, 1, GATE_Z1), Direction.SOUTH, "spruce_door", opened=True)
    # passage lights
    light(b, (12, 4, 4), "lantern[hanging=true]")
    for x in (10, 14):
        light(b, (x, 3, 0), "wall_torch", facing=Direction.NORTH)
        light(b, (x, 3, 8), "wall_torch", facing=Direction.SOUTH)
    # gallery furnishing: a table under the windows and two lamps
    furnish(b, Region.corners((11, 6, 2), (13, 7, 4)), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"), cluster=Cluster.TABLE,
        facing=Direction.SOUTH)
    light(b, (10, 6, 6), "lantern")
    light(b, (14, 6, 6), "lantern")


def tower(b: BuildContext, t: Tower) -> None:
    shell = t.region(0, 1, 0, 8, WALL_TOP, 8)
    floor(b, t.region(0, 0, 0, 8, 0, 8), GROUND_FLOOR)
    walls(b, shell, STONE)
    for y in (DECK2, DECK3):
        floor(b, t.region(1, y, 1, 7, y, 7), DECK)

    # pilaster bands near each corner keep every face broken
    for face, outward in ((shell.face(Direction.NORTH), Direction.NORTH),
                          (shell.face(Direction.SOUTH), Direction.SOUTH)):
        wall_relief(b, face, RELIEF, outward=outward, pitch=6)
    side = shell.face(t.out())
    side = Region.corners((side.min.x, 8, 0), (side.max.x, WALL_TOP, 8))
    wall_relief(b, side, RELIEF, outward=t.out(), pitch=6)

    # stairs: ground to first floor along the outer wall, first to second along the north wall
    stairwell(b, t.region(1, 1, 2, 1, 5, 6), "spruce_stairs", facing=Direction.SOUTH,
              railing="spruce_fence")
    stairwell(b, t.region(2, 6, 1, 6, 10, 1), "spruce_stairs", facing=t.inn(),
              railing="spruce_fence")

    # doors
    door(b, (t.x(8), 1, 4), t.out(), "spruce_door")  # from the passage
    door(b, (t.x(4), 1, 8), Direction.SOUTH, "spruce_door")  # from the bailey
    door(b, (t.x(0), 6, 3), t.out(), "spruce_door")  # onto the wall-walk
    box(b, Region.corners((t.x(8), 6, 4), (t.x(8), 7, 4)), "air")
    door(b, (t.x(8), 6, 4), t.inn(), "spruce_door")  # into the gallery

    # arrow slits and windows
    for y0 in (2, 7, 12):
        framed_opening(b, t.region(4, y0, 0, 4, y0 + 1, 0), DRESSING, outward=Direction.NORTH)
    for y0 in (7, 12):
        framed_opening(b, t.region(4, y0, 8, 4, y0 + 1, 8), DRESSING, outward=Direction.SOUTH)
    framed_opening(b, t.region(0, 12, 4, 0, 13, 4), DRESSING, outward=t.out())

    # roof
    roof = hip_roof(b, shell, ROOF, pitch=2)
    roof_trim(b, roof, ROOF, verge=False, fascia=False)
    # wall plate and loft deck under the skin, then the rafters' bed so every course bears
    floor(b, t.region(0, WALL_TOP + 1, 0, 8, WALL_TOP + 1, 8), "spruce_planks")
    plan = RoofPlan.hip(shell, pitch=2)
    for x in range(shell.min.x, shell.max.x + 1):
        for z in range(shell.min.z, shell.max.z + 1):
            top = plan.skin_y(x, z) - 1
            if "air" not in str(b.get_block(x, top, z)):
                top -= 1
            if top >= WALL_TOP + 2:
                pillar(b, Region.corners((x, WALL_TOP + 2, z), (x, top, z)), "spruce_planks")

    # rooms: guard room, bunk room, armoury
    furnish(b, t.region(5, 1, 1, 6, 2, 3), MaterialSet.of(
        "spruce_slab", secondary="spruce_fence", trim="spruce_stairs"),
        cluster=Cluster.TABLE, facing=Direction.SOUTH)
    light(b, (t.x(7), 1, 7), "lantern")
    light(b, (t.x(3), 1, 1), "lantern")
    furnish(b, t.region(5, 6, 6, 6, 6, 7), MaterialSet.of("red_bed", secondary="barrel"),
            cluster=Cluster.BED, facing=Direction.NORTH)
    light(b, (t.x(7), 6, 2), "lantern")
    furnish(b, t.region(2, 11, 7, 6, 12, 7), MaterialSet.of(
        [("barrel", 2), ("smithing_table", 1), ("grindstone", 1)], secondary="spruce_slab"),
        cluster=Cluster.COUNTER, facing=Direction.NORTH)
    light(b, (t.x(1), 11, 4), "lantern")
    light(b, (t.x(7), 11, 4), "lantern")


def curtain(b: BuildContext, t: Tower) -> None:
    # a solid wall body, walk on top at the first-floor level, merlons on the field side
    floor(b, t.region(-CURTAIN_LEN, 0, 0, -1, 0, 8), GROUND)
    body = t.region(-CURTAIN_LEN, 1, 2, -1, 5, 6)
    box(b, body, STONE)
    floor(b, t.region(-CURTAIN_LEN, 5, 3, -1, 5, 5), "smooth_stone")
    box(b, t.region(-CURTAIN_LEN, 6, 2, -1, 6, 2), STONE)  # field parapet
    for dx in range(-CURTAIN_LEN, 0, 2):
        box(b, t.region(dx, 7, 2, dx, 7, 2), STONE)  # merlons
    box(b, t.region(-CURTAIN_LEN, 6, 6, -1, 6, 6), "stone_brick_wall")  # bailey rail
    box(b, t.region(-CURTAIN_LEN, 6, 3, -CURTAIN_LEN, 6, 5), "stone_brick_wall")  # end rail
    light(b, (t.x(-3), 7, 6), "lantern")


def build(b: BuildContext) -> None:
    apron(b, FOOTPRINT, GROUND, margin=2, path=Direction.NORTH)
    floor(b, Region.corners((11, 0, 9), (13, 0, 10)), GROUND, role="trim")
    gate_and_gallery(b)
    for t in (Tower(0, True), Tower(16, False)):
        tower(b, t)
        curtain(b, t)
    weather(b, Region.corners((-CURTAIN_LEN, 1, 0), (24 + CURTAIN_LEN, 4, 8)),
            "mossy_stone_bricks", chance=0.15, cluster=1, find="stone_bricks")
