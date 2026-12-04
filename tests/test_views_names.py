"""The D8 grammar, read and spelled back.

The refusals carry as much weight here as the parses. A grammar that accepts `iso_45` alongside
`iso_045` writes two files for one picture, and a grammar that accepts `sec_x07_s` accepts a name
no clip can be taken from, so every refusal asserts that the message names what is wrong rather
than only that something was raised.

The clip counts are step 3's numbers (`tests/test_views_clip.py`) reached through a name instead
of through a function call. That they agree is the whole point of this module: the name is a way
of asking for a clip and not a second implementation of one.
"""

from collections.abc import Callable

import pytest

from baumeister.grid import Grid
from baumeister.views import (
    Axis,
    Camera,
    CameraKind,
    Clip,
    EmptyBuild,
    FlatView,
    Side,
    TexturedView,
    UnknownView,
    clipped,
    parse_view,
    view_name,
)

GridFactory = Callable[[str], Grid]

D8_NAMES = (
    "iso_045",
    "iso_135",
    "iso_225",
    "iso_315",
    "top",
    "cut_y05",
    "sec_z07_s",
    "elev_n",
    "elev_e",
    "elev_s",
    "elev_w",
    "plan_y01",
)

HUT_CELLS = 222
HUT_CUT_CELLS = 141
HUT_SECTION_CELLS = 110


def textured(name: str) -> TexturedView:
    view = parse_view(name)
    assert isinstance(view, TexturedView)
    return view


def test_the_four_iso_names_differ_only_in_azimuth() -> None:
    cameras = [textured(f"iso_{azimuth:03d}").camera for azimuth in (45, 135, 225, 315)]

    assert cameras == [
        Camera(kind=CameraKind.ISO, azimuth=azimuth, elevation=30)
        for azimuth in (45, 135, 225, 315)
    ]


def test_top_looks_straight_down_and_clips_nothing() -> None:
    view = parse_view("top")

    assert view == TexturedView(
        name="top", camera=Camera(kind=CameraKind.TOP, azimuth=0, elevation=90), clip=None
    )


def test_a_cutaway_is_the_iso_045_camera_over_a_clip_below() -> None:
    view = parse_view("cut_y04")

    assert view == TexturedView(
        name="cut_y04",
        camera=Camera(kind=CameraKind.ISO, azimuth=45, elevation=30),
        clip=Clip(axis=Axis.Y, coordinate=4, side=None),
    )


@pytest.mark.parametrize(
    ("name", "axis", "side", "azimuth"),
    [
        ("sec_z05_s", Axis.Z, Side.SOUTH, 0),
        ("sec_z05_n", Axis.Z, Side.NORTH, 180),
        ("sec_x05_e", Axis.X, Side.EAST, 90),
        ("sec_x05_w", Axis.X, Side.WEST, 270),
    ],
)
def test_a_section_names_the_side_the_camera_stands_on(
    name: str, axis: Axis, side: Side, azimuth: int
) -> None:
    view = parse_view(name)

    assert view == TexturedView(
        name=name,
        camera=Camera(kind=CameraKind.SECTION, azimuth=azimuth, elevation=0),
        clip=Clip(axis=axis, coordinate=5, side=side),
    )


@pytest.mark.parametrize("side", list(Side))
def test_an_elevation_is_a_flat_view_of_one_side(side: Side) -> None:
    view = parse_view(f"elev_{side}")

    assert view == FlatView(name=f"elev_{side}", side=side, y=None)


def test_a_plan_is_a_flat_view_at_a_height() -> None:
    assert parse_view("plan_y01") == FlatView(name="plan_y01", side=None, y=1)


@pytest.mark.parametrize(
    "name", [*D8_NAMES, "cut_y100", "iso_000", "iso_359", "sec_x03_w", "plan_y120"]
)
def test_every_legal_name_is_spelled_back_as_itself(name: str) -> None:
    assert view_name(parse_view(name)) == name


@pytest.mark.parametrize(
    ("name", "says"),
    [
        ("ISO_045", "no prefix"),
        ("iso_45", "second spelling of 'iso_045'"),
        ("iso_0045", "second spelling of 'iso_045'"),
        ("iso_360", "azimuth of 360"),
        ("sec_x07_s", "which name different planes"),
        ("sec_y03_n", "'y' where the axis"),
        ("sec_z03", "before the side the camera stands on"),
        ("cut_y", "'' where a whole number belongs"),
        ("cut_yab", "'ab' where a whole number belongs"),
        ("cut_z04", "'z' where the axis letter y belongs"),
        ("elev_x", "'x' where one of the sides"),
        ("plan_z01", "'z' where the axis letter y belongs"),
        ("", "no prefix"),
        ("iso_045 ", "'045 ' where a whole number belongs"),
        ("cam_kitchen", "interior cameras P3 brings"),
    ],
)
def test_a_name_outside_the_grammar_is_refused_with_a_reason(name: str, says: str) -> None:
    with pytest.raises(UnknownView) as refused:
        parse_view(name)

    assert says in str(refused.value)


def test_the_two_digit_padding_is_a_minimum_and_not_a_width() -> None:
    assert textured("cut_y100").clip == Clip(axis=Axis.Y, coordinate=100, side=None)


@pytest.mark.parametrize(
    ("name", "cells"),
    [
        ("iso_045", HUT_CELLS),
        ("top", HUT_CELLS),
        ("cut_y04", HUT_CUT_CELLS),
        ("sec_z05_s", HUT_SECTION_CELLS),
    ],
)
def test_a_name_clips_the_hut_the_way_step_three_does(
    fixture_grid: GridFactory, name: str, cells: int
) -> None:
    hut = fixture_grid("hut")

    assert len(clipped(hut, parse_view(name))) == cells


def test_a_flat_name_clips_nothing(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")

    assert len(clipped(hut, parse_view("plan_y01"))) == HUT_CELLS


def test_a_view_of_an_empty_build_has_no_corner_to_measure_from() -> None:
    with pytest.raises(EmptyBuild):
        clipped(Grid(), parse_view("cut_y04"))
