"""The view grammar: a name in, a value out, and the clip that name asks for.

D8 fixes the names a view can be called by. This module is the only place that knows them, and
it knows nothing else: it reads text, it returns a camera and a clip, and the one function that
touches a grid hands the work straight to `clip`. That is what keeps the package's promise that
it starts no Node process and reads no asset, and it is why `query` can parse `plan_y01` without
paying for a renderer.

A name is lowercase and exact, and the rule that enforces it is not a table of spellings but a
round trip: every name is read into a value, the value is spelled back, and a name that does not
come back as itself is refused. So `iso_45`, `iso_0045` and `cut_y4` all fail for the same
stated reason, and `cut_y100` passes, because D8's zero padding is a minimum and not a width
(`space.label`). Two spellings of one view would put two files in one directory for one picture.

Azimuth 0 is the camera due south looking north and azimuth increases toward the east. That is a
measurement against the renderer and not a convention chosen here: a slab with three coloured
edges, rendered at four cameras, put the south edge face on at azimuth 0 and the east edge face
on at azimuth 90. `renderer/fixtures/compass.job.json` pins it in the language that draws it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from baumeister.grid import Grid
from baumeister.views.clip import clip_below, clip_half
from baumeister.views.errors import ViewError
from baumeister.views.space import Axis, BuildSpace, Side, label

ISO_ELEVATION: Final = 30
"""D7: every isometric view looks down from 30 degrees, so a name carries only its azimuth."""

TOP_ELEVATION: Final = 90
SECTION_ELEVATION: Final = 0
CUT_AZIMUTH: Final = 45
"""D8: a dollhouse cutaway is viewed from `iso_045`."""

AZIMUTH_PAD: Final = 3
TURN: Final = 360

SIDE_AZIMUTH: Final = {Side.SOUTH: 0, Side.EAST: 90, Side.NORTH: 180, Side.WEST: 270}
"""Azimuth 0 is the camera due south looking north, increasing toward the east.

A section names the side the camera stands on, which is also the half `clip_half` removes, so
D8's `sec_z07_s` is "camera on the south looking north, the south half removed" and both halves
of that sentence are the same letter.
"""

TOP_NAME: Final = "top"
ISO_PREFIX: Final = "iso_"
CUT_PREFIX: Final = "cut_"
SECTION_PREFIX: Final = "sec_"
ELEVATION_PREFIX: Final = "elev_"
PLAN_PREFIX: Final = "plan_"
RESERVED_PREFIX: Final = "cam_"
"""D2 reserves a name for the interior cameras P3 brings. Reserved in code, not in prose."""

SIDE_SEPARATOR: Final = "_"
DIGITS: Final = "0123456789"
SECTION_AXES: Final = (Axis.X, Axis.Z)
EXAMPLES: Final = "iso_045, top, cut_y04, sec_z05_s, elev_n or plan_y01"


class UnknownView(ViewError):
    """A view name is not in the D8 grammar."""


class CameraKind(StrEnum):
    ISO = "iso"
    TOP = "top"
    SECTION = "section"


@dataclass(frozen=True)
class Camera:
    """What D12 records under `camera`. Node reads only the two angles."""

    kind: CameraKind
    azimuth: int
    elevation: int


@dataclass(frozen=True)
class Clip:
    """What D12 records under `clip`. Every coordinate is build space."""

    axis: Axis
    coordinate: int
    side: Side | None
    """None for a dollhouse cut, which removes everything at or above the coordinate."""


@dataclass(frozen=True)
class TexturedView:
    """A name Node draws: iso_NNN, top, cut_yNN, sec_<axis>NN_<side>."""

    name: str
    camera: Camera
    clip: Clip | None


@dataclass(frozen=True)
class FlatView:
    """A name Python draws as a diagram (step 3): elev_<side>, plan_yNN."""

    name: str
    side: Side | None
    y: int | None


View = TexturedView | FlatView


def parse_view(name: str) -> View:
    """One name in the D8 grammar as a value. Raises UnknownView on anything else.

    Lowercase and exact: `iso_45`, `ISO_045` and `iso_0045` are all refused, because two
    spellings of one view would write two files for one picture. A `sec` name whose axis letter
    and side letter disagree is refused too: the side already fixes the axis (`space.Side.axis`),
    so `clip_half` cannot represent it.
    """
    if name.startswith(RESERVED_PREFIX):
        raise _refuse(
            name,
            f"the {RESERVED_PREFIX} prefix, which is reserved for the interior cameras P3 brings",
        )
    view = _read(name)
    if view.name != name:
        raise _refuse(name, f"a second spelling of {view.name!r}, and one view has one name")
    return view


def view_name(view: View) -> str:
    """The name a view is spelled with. `view_name(parse_view(n)) == n` for every legal n.

    The name is part of the value because it is the view's identity everywhere downstream: the
    PNG is called after it, the job carries it and `views.json` keys on it. Parsing is the one
    place a spelling is decided, and this is the accessor that says so.
    """
    return view.name


def clipped(grid: Grid, view: View) -> Grid:
    """The grid this view is drawn from: the whole grid, or one clip of it.

    Converts the name's build coordinate to the world coordinate `clip_below` and `clip_half`
    take, through `BuildSpace`, which is the one place the two frames meet. Raises EmptyBuild on
    an empty grid, because a build with nothing in it has no corner to measure a name from.
    """
    space = BuildSpace.of(grid)
    clip = view.clip if isinstance(view, TexturedView) else None
    if clip is None:
        return grid
    coordinate = space.world(clip.axis, clip.coordinate)
    if clip.side is None:
        return clip_below(grid, coordinate)
    return clip_half(grid, clip.side, coordinate)


def _read(name: str) -> View:
    if name == TOP_NAME:
        return TexturedView(
            name=TOP_NAME,
            camera=Camera(kind=CameraKind.TOP, azimuth=0, elevation=TOP_ELEVATION),
            clip=None,
        )
    for prefix, read in _READERS:
        if name.startswith(prefix):
            return read(name, name[len(prefix) :])
    raise _refuse(name, "no prefix the grammar knows")


def _iso(name: str, rest: str) -> View:
    azimuth = _number(name, rest)
    if azimuth >= TURN:
        raise _refuse(
            name, f"an azimuth of {azimuth}, where 000 to {TURN - 1} degrees clockwise belongs"
        )
    return TexturedView(
        name=f"{ISO_PREFIX}{azimuth:0{AZIMUTH_PAD}d}",
        camera=Camera(kind=CameraKind.ISO, azimuth=azimuth, elevation=ISO_ELEVATION),
        clip=None,
    )


def _cut(name: str, rest: str) -> View:
    coordinate = _number(name, _after(name, rest, Axis.Y, "a dollhouse cut is taken on y"))
    return TexturedView(
        name=f"{CUT_PREFIX}{Axis.Y}{label(coordinate)}",
        camera=Camera(kind=CameraKind.ISO, azimuth=CUT_AZIMUTH, elevation=ISO_ELEVATION),
        clip=Clip(axis=Axis.Y, coordinate=coordinate, side=None),
    )


def _section(name: str, rest: str) -> View:
    axis = _axis(name, rest[:1])
    digits, separator, letter = rest[1:].partition(SIDE_SEPARATOR)
    if not separator:
        raise _refuse(name, f"no {SIDE_SEPARATOR!r} before the side the camera stands on")
    side = _side(name, letter)
    if side.axis is not axis:
        raise _refuse(
            name,
            f"the axis {axis} and the side {side}, which name different planes; the side already "
            f"fixes the axis, so {SECTION_PREFIX}{side.axis}{digits}_{side} is the name meant",
        )
    coordinate = _number(name, digits)
    return TexturedView(
        name=f"{SECTION_PREFIX}{axis}{label(coordinate)}{SIDE_SEPARATOR}{side}",
        camera=Camera(
            kind=CameraKind.SECTION, azimuth=SIDE_AZIMUTH[side], elevation=SECTION_ELEVATION
        ),
        clip=Clip(axis=axis, coordinate=coordinate, side=side),
    )


def _elevation(name: str, rest: str) -> View:
    side = _side(name, rest)
    return FlatView(name=f"{ELEVATION_PREFIX}{side}", side=side, y=None)


def _plan(name: str, rest: str) -> View:
    y = _number(name, _after(name, rest, Axis.Y, "a plan is read at a height"))
    return FlatView(name=f"{PLAN_PREFIX}{Axis.Y}{label(y)}", side=None, y=y)


_READERS: Final[tuple[tuple[str, Callable[[str, str], View]], ...]] = (
    (ISO_PREFIX, _iso),
    (CUT_PREFIX, _cut),
    (SECTION_PREFIX, _section),
    (ELEVATION_PREFIX, _elevation),
    (PLAN_PREFIX, _plan),
)


def _after(name: str, rest: str, axis: Axis, because: str) -> str:
    if not rest.startswith(axis):
        raise _refuse(name, f"{rest[:1]!r} where the axis letter {axis} belongs, because {because}")
    return rest[1:]


def _number(name: str, text: str) -> int:
    if not text or any(character not in DIGITS for character in text):
        raise _refuse(name, f"{text!r} where a whole number belongs")
    return int(text)


def _axis(name: str, letter: str) -> Axis:
    for axis in SECTION_AXES:
        if letter == axis:
            return axis
    letters = " or ".join(SECTION_AXES)
    raise _refuse(name, f"{letter!r} where the axis {letters} a section cuts belongs")


def _side(name: str, letter: str) -> Side:
    for side in Side:
        if letter == side:
            return side
    letters = ", ".join(Side)
    raise _refuse(name, f"{letter!r} where one of the sides {letters} belongs")


def _refuse(name: str, found: str) -> UnknownView:
    return UnknownView(
        f"{name!r} is not a view name: it has {found}. Expected one of {EXAMPLES} (D8)"
    )
