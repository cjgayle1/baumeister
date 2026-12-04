"""A projection as a flat diagram: one colour per material, air as paper.

Keyed by material and not by shown state (DP8), unlike the ASCII plan beside it. The palette
holds 54 slots and shares one grey past them, so splitting by orientation would push a real build
into the grey and buy nothing: two facings of one block would be two similar colours nobody can
name, and colour is a weak channel with no legend beside it.

Diagrammatic and not textured, which is the ledger's ruling: this is the PNG twin of the ASCII
plan, and a texture-averaged plan would be a muddy version of the `top` view rather than a
drawing. Textures are Node's job.

The palette is 54 colours generated at import from 18 hues across three saturation and value
rings, so it is a formula rather than 54 hand-picked values nobody can check. A material's
preferred slot is sha256 of its namespaced name, never the builtin `hash`, which is salted per
process and would make the same build two different pictures. Materials claim slots in ascending
name order, and a taken slot is probed past by a stride that changes both hue and ring, because
the neighbouring slot is the most similar colour in the palette and a collision resolved by
stepping one place trades a duplicate for a near-duplicate.

The residual cost, stated rather than hidden: a build that gains a material can change the colour
of a material it collided with. Any collision rule is a function of the material set; this one is
deterministic given the set, and the ASCII plan's legend is the disambiguator.
"""

from __future__ import annotations

import colorsys
import hashlib
from collections.abc import Mapping, Sequence
from typing import Final

from baumeister.views.errors import ViewError
from baumeister.views.png import PALETTE_LIMIT, Rgb, indexed_png
from baumeister.views.projection import Projection

Slots = tuple[list[Rgb], dict[str, int]]

BACKGROUND: Final = Rgb(0xDD, 0xE4, 0xEA)
"""The pale blue-grey the ledger fixed for the textured renders, so a plan sits beside an iso
view without a jarring change of paper."""

OVERFLOW: Final = Rgb(0x33, 0x33, 0x33)
HUES: Final = 18
RINGS: Final = ((0.62, 0.88), (0.42, 0.60), (0.85, 0.46))
PROBE_STRIDE: Final = 19
TARGET_SIDE: Final = 1600
MAX_SIDE: Final = 2000
MIN_SCALE: Final = 8
MAX_SCALE: Final = 32
CHANNEL: Final = 255


def _build_palette() -> tuple[Rgb, ...]:
    return tuple(
        Rgb(*(round(channel * CHANNEL) for channel in colorsys.hsv_to_rgb(hue / HUES, *ring)))
        for ring in RINGS
        for hue in range(HUES)
    )


PALETTE: Final[tuple[Rgb, ...]] = _build_palette()
"""HUES hues across RINGS saturation and value rings, ring by ring.

Ring-major on purpose: PROBE_STRIDE is HUES + 1, so a probe lands one ring down and one hue
along, changing both at once.
"""


def preferred_slot(material: str) -> int:
    """sha256 of the namespaced name, modulo len(PALETTE).

    hashlib and never the builtin hash, which is salted per process and would make the same build
    two different pictures.
    """
    return int.from_bytes(hashlib.sha256(material.encode("utf-8")).digest(), "big") % len(PALETTE)


def assign(materials: Sequence[str]) -> Mapping[str, Rgb]:
    """One colour per material, ascending by name, each claiming its preferred slot.

    A taken slot is probed past by PROBE_STRIDE, which is coprime with len(PALETTE) so the probe
    still reaches every slot, and which lands one hue and one ring away rather than on the
    neighbouring colour. Past len(PALETTE) materials the rest share OVERFLOW.
    """
    taken: set[int] = set()
    colours: dict[str, Rgb] = {}
    for index, material in enumerate(sorted(set(materials))):
        if index >= len(PALETTE):
            colours[material] = OVERFLOW
            continue
        slot = preferred_slot(material)
        while slot in taken:
            slot = (slot + PROBE_STRIDE) % len(PALETTE)
        taken.add(slot)
        colours[material] = PALETTE[slot]
    return colours


def scale_for(longest: int) -> int:
    """Cells to pixels: near TARGET_SIDE on the longest side, clamped to MIN_SCALE..MAX_SCALE,
    then clamped down so no side passes MAX_SIDE.

    A build over about 250 cells a side therefore falls below eight pixels a cell, which is the
    honest consequence of the harness budget, and one over MAX_SIDE cells cannot be drawn inside
    it at all and comes back as zero.
    """
    near = min(max(TARGET_SIDE // longest, MIN_SCALE), MAX_SCALE)
    return min(near, MAX_SIDE // longest)


def _indexed(materials: Sequence[str], colours: Mapping[str, Rgb]) -> Slots:
    """The PLTE and the index of every material in it: one entry per distinct colour.

    BACKGROUND takes index 0 and seeds the table, so a material painted the colour of the paper
    shares air's index instead of claiming a second entry for the same colour. No palette colour
    equals BACKGROUND (a test asserts the clearance), so that case does not arise on any real
    projection and the seeding costs nothing.

    One entry per colour rather than per material is what keeps the chunk bounded: `assign` hands
    everything past its 54 slots the same OVERFLOW grey, so a build of any width writes at most 56
    entries and the encoder's limit stops being a limit on how many materials a build may hold.
    """
    palette = [BACKGROUND]
    at = {BACKGROUND: 0}
    slots: dict[str, int] = {}
    for material in materials:
        colour = colours[material]
        index = at.get(colour)
        if index is None:
            index = len(palette)
            at[colour] = index
            palette.append(colour)
        slots[material] = index
    return palette, slots


def diagram_png(projection: Projection) -> bytes:
    """The projection as a flat indexed-colour PNG: one colour per distinct material colour, air
    as BACKGROUND, every cell a square of scale_for(...) pixels.

    The PLTE limit is on distinct colours and not on materials. `assign` shares OVERFLOW among
    everything past its 54 slots, so no projection of real blocks reaches PALETTE_LIMIT and the
    ViewError below is the impossible case stated rather than a bare ValueError out of the
    encoder.
    """
    longest = max(len(projection.columns), len(projection.rows))
    scale = scale_for(longest)
    if scale < 1:
        raise ViewError(
            f"a projection {longest} cells across cannot be drawn inside the {MAX_SIDE} pixel "
            f"budget at even one pixel a cell; clip it, or read it as text"
        )
    materials = projection.materials()
    palette, slots = _indexed(materials, assign(materials))
    if len(palette) > PALETTE_LIMIT:
        raise ViewError(
            f"this projection holds {len(palette)} distinct colours and an indexed PNG carries "
            f"at most {PALETTE_LIMIT}; the colours a diagram draws with are bounded, so nothing "
            f"built out of blocks reaches this"
        )
    rows: list[bytes] = []
    for cells in projection.cells:
        line = bytes(index for state in cells for index in (slots.get(state.name, 0),) * scale)
        rows.extend([line] * scale)
    return indexed_png(palette, rows)
