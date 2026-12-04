"""The palette's measured properties, not its values.

Asserting 54 literal RGB triples would be a golden nobody could review. Asserting that they are
distinct, that none disappears into the paper, that none is the D9 placeholder magenta, and that
the worst a probe can do beats the worst a neighbouring slot can do, says what the palette is
actually for.

Measured on this palette: the nearest entry to the background is 136 away, the closest pair
anywhere in it is 21, the closest pair among the hut's seven materials is 33 and among
`gate_p1`'s eight is 71. The hut's 33 is the weakest pair on either fixture, two dark greens on
adjacent slots, and it is the case the plan's override-table follow-up would answer if the owner
finds it misleading at the gate.
"""

import struct
import zlib
from collections.abc import Callable, Mapping, Sequence
from itertools import combinations
from math import dist, gcd

import pytest

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import Projection, Side, ViewError, clip_below, elevation, plan
from baumeister.views.diagram import (
    BACKGROUND,
    MAX_SIDE,
    OVERFLOW,
    PALETTE,
    PROBE_STRIDE,
    assign,
    diagram_png,
    preferred_slot,
    scale_for,
)
from baumeister.views.png import Rgb

GridFactory = Callable[[str], Grid]

PLACEHOLDER = (0xFF, 0x00, 0xFF)
PAPER_CLEARANCE = 100
PALETTE_CLEARANCE = 20
FIXTURE_CLEARANCE = 30
BYTE_BUDGET = 500_000
COBBLESTONE_SLOT = 4
HUT_CUT_Y = 4
WIDE = 300
"""More materials than an eight-bit index has room for, one entry each.

The number the owed ledger line was about: the tiers name 238 blocks today and P3 widens the decor
tier, so a flat projection of the whole vocabulary is the case that used to crash the encoder.
"""


def palette_of(raw: bytes) -> list[tuple[int, int, int]]:
    at = len(b"\x89PNG\r\n\x1a\n")
    while at < len(raw):
        (length,) = struct.unpack(">I", raw[at : at + 4])
        if raw[at + 4 : at + 8] == b"PLTE":
            body = raw[at + 8 : at + 8 + length]
            return [
                (body[place], body[place + 1], body[place + 2]) for place in range(0, length, 3)
            ]
        at += 12 + length
    raise AssertionError("the image carries no PLTE chunk")


def size_of(raw: bytes) -> tuple[int, int]:
    return struct.unpack(">II", raw[16:24])


def first_scanline(raw: bytes) -> bytes:
    """The palette indexes of the top row of pixels.

    Every scanline `diagram_png` writes carries filter type 0, so the row is the byte after the
    filter byte onward and no unfiltering is needed.
    """
    width, _ = size_of(raw)
    body = bytearray()
    at = len(b"\x89PNG\r\n\x1a\n")
    while at < len(raw):
        (length,) = struct.unpack(">I", raw[at : at + 4])
        if raw[at + 4 : at + 8] == b"IDAT":
            body += raw[at + 8 : at + 8 + length]
        at += 12 + length
    return zlib.decompress(bytes(body))[1 : width + 1]


def test_the_palette_is_fifty_four_colours_none_of_them_reserved() -> None:
    assert len(PALETTE) == 54
    assert len(set(PALETTE)) == len(PALETTE)
    assert BACKGROUND not in PALETTE
    assert OVERFLOW not in PALETTE
    assert PLACEHOLDER not in PALETTE


def test_no_material_disappears_into_the_paper() -> None:
    assert min(dist(entry, BACKGROUND) for entry in PALETTE) >= PAPER_CLEARANCE


def test_no_two_slots_in_the_palette_are_the_same_colour_twice_over() -> None:
    assert min(dist(one, other) for one, other in combinations(PALETTE, 2)) >= PALETTE_CLEARANCE


def test_a_materials_slot_is_the_same_in_every_process() -> None:
    assert preferred_slot("minecraft:cobblestone") == COBBLESTONE_SLOT
    assert preferred_slot("minecraft:oak_planks") == 1


def test_the_probe_reaches_every_slot_and_lands_further_off_than_a_step_would() -> None:
    slots = range(len(PALETTE))
    probed = [dist(PALETTE[slot], PALETTE[(slot + PROBE_STRIDE) % len(PALETTE)]) for slot in slots]
    stepped = [dist(PALETTE[slot], PALETTE[(slot + 1) % len(PALETTE)]) for slot in slots]

    assert gcd(PROBE_STRIDE, len(PALETTE)) == 1
    assert min(probed) > min(stepped)
    assert min(probed) >= 70


def test_the_fixtures_get_colours_nobody_would_read_as_one(fixture_grid: GridFactory) -> None:
    for name in ("hut", "gate_p1"):
        materials = sorted({state.name for _, state in fixture_grid(name).blocks()})

        colours = assign(materials)

        assert len(set(colours.values())) == len(materials)
        closest = min(dist(one, other) for one, other in combinations(colours.values(), 2))
        assert closest >= FIXTURE_CLEARANCE, f"{name} has two colours {closest:.0f} apart"


def test_a_colour_follows_the_material_set_and_not_the_order_it_arrived_in() -> None:
    materials = ["minecraft:stone", "minecraft:oak_planks", "minecraft:glass"]

    assert assign(materials) == assign(list(reversed(materials)))


def test_every_slot_is_claimed_before_any_is_shared() -> None:
    materials = [f"minecraft:m{index:03d}" for index in range(len(PALETTE))]

    colours = assign(materials)

    assert set(colours.values()) == set(PALETTE)


def test_past_the_palette_the_rest_of_the_materials_share_one_colour() -> None:
    materials = [f"minecraft:m{index:03d}" for index in range(len(PALETTE) + 2)]

    colours = assign(materials)

    assert colours[materials[-1]] == OVERFLOW
    assert colours[materials[-2]] == OVERFLOW
    assert sum(1 for colour in colours.values() if colour == OVERFLOW) == 2


def test_a_small_build_is_drawn_big_and_a_large_one_small() -> None:
    assert scale_for(10) == 32
    assert scale_for(50) == 32
    assert scale_for(60) == 26
    assert scale_for(200) == 8


def test_no_diagram_ever_passes_the_harness_pixel_budget() -> None:
    assert all(scale_for(longest) * longest <= MAX_SIDE for longest in range(1, 4001))
    assert scale_for(MAX_SIDE) == 1
    assert scale_for(MAX_SIDE + 1) == 0


def test_the_huts_plan_is_a_small_indexed_png_of_its_own_materials(
    fixture_grid: GridFactory,
) -> None:
    drawn = plan(fixture_grid("hut"), 1)

    raw = diagram_png(drawn)

    assert size_of(raw) == (288, 320)
    assert len(raw) < BYTE_BUDGET
    assert palette_of(raw) == [BACKGROUND, *assign(drawn.materials()).values()]
    assert len(palette_of(raw)) == len(drawn.materials()) + 1


def test_a_cutaway_and_its_elevation_are_the_same_picture_size(
    fixture_grid: GridFactory,
) -> None:
    hut = fixture_grid("hut")
    frame = hut.bounds()

    whole = diagram_png(elevation(hut, Side.SOUTH))
    cutaway = diagram_png(elevation(clip_below(hut, HUT_CUT_Y), Side.SOUTH, frame=frame))

    assert size_of(whole) == size_of(cutaway)


def test_the_same_projection_twice_is_the_same_bytes(fixture_grid: GridFactory) -> None:
    drawn = plan(fixture_grid("hut"), 1)

    assert diagram_png(drawn) == diagram_png(drawn)


def flat(materials: Sequence[str]) -> Projection:
    """One row of cells, one material each, in a projection nothing else has to be true of."""
    return Projection(
        name="plan_y00",
        cells=(tuple(BlockState(material) for material in materials),),
        columns=tuple(range(len(materials))),
        rows=(0,),
        horizontal="x east",
        vertical="z south",
    )


def test_a_projection_wider_than_the_palette_still_fits_the_plte() -> None:
    materials = [f"minecraft:m{index:03d}" for index in range(WIDE)]

    raw = diagram_png(flat(materials))

    palette = palette_of(raw)
    assert len(palette) <= len(PALETTE) + 2
    assert OVERFLOW in palette
    assert palette.count(OVERFLOW) == 1
    assert size_of(raw) == (WIDE * scale_for(WIDE), scale_for(WIDE))


def test_the_materials_past_the_palette_all_index_one_entry() -> None:
    materials = [f"minecraft:m{index:03d}" for index in range(WIDE)]

    raw = diagram_png(flat(materials))

    palette = palette_of(raw)
    scale = scale_for(WIDE)
    drawn = [first_scanline(raw)[column * scale] for column in range(WIDE)]
    overflowing = [index for index in drawn if palette[index] == OVERFLOW]
    assert len(set(drawn)) == len(PALETTE) + 1
    assert len(set(overflowing)) == 1
    assert len(overflowing) == WIDE - len(PALETTE)


def test_a_projection_of_more_colours_than_an_index_carries_is_a_view_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    materials = [f"minecraft:m{index:03d}" for index in range(WIDE)]

    def one_colour_each(names: Sequence[str]) -> Mapping[str, Rgb]:
        return {name: Rgb(index, index, 0) for index, name in enumerate(sorted(names))}

    monkeypatch.setattr("baumeister.views.diagram.assign", one_colour_each)

    with pytest.raises(ViewError) as refused:
        diagram_png(flat(materials))

    assert "distinct colours" in str(refused.value)
