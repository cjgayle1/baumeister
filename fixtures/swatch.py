"""The style swatch: the rustic medieval palette on a real wall, roof and floor, for the eye.

A test can say every block the style file names is in the registry and in a tier. It cannot say
whether the wall reads as stone under a roof that reads as a roof, or whether the base course
is darker than the wall above it. This sheet is what answers that, and it is the artifact the
owner rules on when the style file parks for review: a picture rather than a list of block ids.

How to read it, west to east: one plain shell per roof the file offers, the default timber roof
first and then every alternate in the file's order, the stone roof today. Every shell is the same
thirteen by nine box at the file's own storey height, on a flagged floor at grade, with the same
door, the same window row and the same weathering at the same chances, so the only thing that
changes from one shell to the next is the roof, and the two compare directly.

What to check. The roof reads as a plane separate from the walls on both shells, which is the
rule the gate cottage broke. The plinth is darker than the wall above it and the wall is darker
and mossier at its foot than under the eave. The dark oak posts, jambs, lintels and shutters read
against the grey stone. The path blends into the grass and the damp band sits at the wall foot
in clumps, not freckles. Nothing is magenta.

Everything drawn comes from the style file, read at build time, so a change to the file changes
the picture with no edit here: the sets are `default_style().materials(part)`, the storey height,
the window rhythm, the overhang and the pitch are its proportions. The two exceptions are the
door and the glazing, `OPENINGS`, which the file names in prose because they are parameters of
`door` and `window_row` rather than roles of any set. The sheet makes exactly two author moves
beyond laying the parts, the base gradient and the eave moss, at the chances written below, so
the owner sees the file's intent and not a builder's hand.

Two things the sheet leaves out on purpose. The wall's trim role, the quoin stone, is not drawn:
the corners carry the frame's posts instead, which is the medieval marker the gate cottage
lacked, and a quoined corner and a posted corner are two answers to one question. And the frame's
trim beam runs one cell proud along the south eave at the loft deck's course, where a wall plate
sits, so the south eave carries a log where the north carries the trim part's fascia slab; both
timbers are on the picture and the eaves say which is which.
"""

from baumeister.api import (
    Direction,
    MaterialSet,
    Region,
    Role,
    apron,
    beam,
    door,
    floor,
    framed_opening,
    gable_roof,
    pillar,
    plinth,
    roof_trim,
    walls,
    weather,
    window_row,
)
from baumeister.block import BlockState
from baumeister.blueprint import BuildContext
from baumeister.registry import default_registry
from baumeister.style import Part, Style, default_style

API_VERSION = 1

WIDTH = 13
"""The south face. Thirteen rather than eleven so a window fits either side of the door: the
door's bay grown a cell each side leaves five cells a side, which is exactly what one framed
window with the file's gap and margin needs."""
LENGTH = 9
PITCH = 18
"""Cells between one shell's west wall and the next. The footprint, the apron's margin on both
sides and one cell of air, so no apron touches the next and no two shells read as one."""

OPENINGS = ("spruce_door", "glass_pane")
"""The door and the glazing, the only two blocks not read from the style file. Both are named in
the file's openings prose; neither is a role of any set."""

MARGIN = 2
"""Turf outside the footprint, the apron's default: pixels are the budget."""
PATH_WIDTH = 3

FOOT_CHANCE = 0.35
"""The damp band at the wall foot: about a third of the two-cell turf ring, half of which sits
under the plinth, so what shows is a broken band rather than a moat."""
BASE_CHANCE = 0.35
"""The lowest two wall courses go over to the darker secondary at about a third: the gradient the
guides ask for, dark and mossy where damp sits, without the base reading as a second material."""
ACCENT_CHANCE = 0.06
"""Cracked stone in the upper wall at one in sixteen, which is under the file's own tenth for
accents and enough to break a flat run without freckling it."""
EAVE_CHANCE = 0.2
"""Moss on the two eave courses at a fifth, in clumps: where water runs off, and never an even
sprinkle over the whole skin."""

BASE_COURSES = 2
CLUSTER = 2
FRECKLE = 1
AXIS = "axis"
ALONG_X = "x"


def build(b: BuildContext) -> None:
    style = default_style()
    roofs = [None, *style.alternates.get(Part.ROOF, {})]
    for index, alternate in enumerate(roofs):
        _shell(b, style, index * PITCH, alternate)


def _shell(b: BuildContext, style: Style, x: int, alternate: str | None) -> None:
    storey = style.proportions.storey_courses
    foot = Region.sized((x, 0, 0), width=WIDTH, height=1, length=LENGTH)
    shell = Region.sized((x, 1, 0), width=WIDTH, height=storey, length=LENGTH)
    wall = style.materials(Part.WALL)
    frame = style.materials(Part.FRAME)
    ground = style.materials(Part.GROUND)
    floors = style.materials(Part.FLOOR)
    roof_set = style.materials(Part.ROOF, alternate=alternate)

    apron(b, foot, ground, margin=MARGIN, depth=1, path=Direction.SOUTH, path_width=PATH_WIDTH)
    weather(
        b,
        foot.outset(MARGIN, y=0),
        ground,
        role=Role.ACCENT,
        chance=FOOT_CHANCE,
        cluster=CLUSTER,
        find=ground.blocks(Role.PRIMARY),
    )

    floor(b, foot, floors)
    deck = shell.inset(1, y=0).face(Direction.UP)
    floor(b, deck, floors, role=Role.SECONDARY)
    beam(b, deck.face(Direction.SOUTH), _along(floors, Role.TRIM))

    walls(b, shell, wall)
    base = Region.corners(shell.min, (shell.max.x, shell.min.y + BASE_COURSES - 1, shell.max.z))
    upper = Region.corners((shell.min.x, base.max.y + 1, shell.min.z), shell.max)
    weather(
        b,
        base,
        wall,
        role=Role.SECONDARY,
        chance=BASE_CHANCE,
        cluster=CLUSTER,
        find=wall.blocks(Role.PRIMARY),
    )
    weather(
        b,
        upper,
        wall,
        role=Role.ACCENT,
        chance=ACCENT_CHANCE,
        cluster=FRECKLE,
        find=wall.blocks(Role.PRIMARY),
    )

    door_cell = (x + WIDTH // 2, shell.min.y, shell.max.z)
    doorway = Region.corners(door_cell, (door_cell[0], door_cell[1] + 1, door_cell[2]))
    bay = doorway.outset(1, y=0, z=0)
    plinth(b, shell, style.materials(Part.PLINTH), courses=1, reserve=bay)

    for corner in shell.corners_at():
        pillar(b, corner, frame)
    plate = Region.corners(
        (shell.min.x - 1, deck.min.y, shell.max.z + 1),
        (shell.max.x + 1, deck.min.y, shell.max.z + 1),
    )
    beam(b, plate, _along(frame, Role.TRIM))
    proportions = style.proportions
    band = Region.corners(
        (shell.min.x, shell.min.y + 1, shell.max.z),
        (shell.max.x, shell.min.y + proportions.window_height, shell.max.z),
    )
    window_row(
        b,
        band,
        frame,
        outward=Direction.SOUTH,
        reserve=bay,
        width=proportions.window_width,
        gap=proportions.window_gap,
        margin=proportions.window_margin,
        glazing=OPENINGS[1],
        shutters=frame.blocks(Role.ACCENT),
    )
    door(b, door_cell, Direction.SOUTH, OPENINGS[0])
    framed_opening(b, doorway, frame, outward=Direction.SOUTH, glazing=None)

    roof = gable_roof(
        b,
        shell,
        roof_set,
        pitch=proportions.pitch,
        overhang=proportions.overhang,
        ends=wall,
    )
    roof_trim(b, roof, style.materials(Part.TRIM))
    eaves = Region.corners(roof.min, (roof.max.x, roof.min.y + 1, roof.max.z))
    weather(
        b,
        eaves,
        roof_set,
        role=Role.ACCENT,
        chance=EAVE_CHANCE,
        cluster=CLUSTER,
        reshape=True,
        find=roof_set.blocks(Role.PRIMARY),
    )


def _along(materials: MaterialSet, role: Role) -> MaterialSet:
    """One role of the set with its grain laid east to west, for a log written by `beam`.

    `beam` writes no orientation of its own, and a log at rest stands upright, so a joist or a
    wall plate drawn from a bare log would show end grain along its whole run. Only a block that
    carries `axis` is turned; the weights are kept.
    """
    registry = default_registry()
    turned = tuple(
        (_turned(state, AXIS in registry.entry(state.name).properties), weight)
        for state, weight in materials.roles[role]
    )
    return MaterialSet(roles={Role.PRIMARY: turned})


def _turned(state: BlockState, carries_axis: bool) -> BlockState:
    return state.with_properties(axis=ALONG_X) if carries_axis else state
