"""An indexed-colour PNG writer over `zlib` and `struct`, both stdlib.

It knows nothing about Minecraft and it is not exported through the package: `diagram` is its only
caller, and keeping it private is what stops a later step from growing a second image path that
bypasses the palette.

Colour type 3 is the whole reason no image dependency is needed here. A flat diagram is a handful
of colours over a large area, so one byte per pixel into a palette compresses to a few hundred
bytes, and the encoder is four length-prefixed chunks with a CRC each. Pillow would buy texture
averaging, and a texture-averaged plan is a muddy version of the `top` view rather than the
honest twin of the ASCII plan; textures are Node's job.

Deterministic: the same palette and the same rows give the same bytes. Nothing here reads a
clock, and zlib at a fixed level is a pure function of its input.
"""

from __future__ import annotations

import struct
import zlib
from collections.abc import Sequence
from typing import Final, NamedTuple

SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
BIT_DEPTH: Final = 8
COLOUR_TYPE_INDEXED: Final = 3
PALETTE_LIMIT: Final = 1 << BIT_DEPTH
COMPRESSION: Final = 6
FILTER_NONE: Final = 0

HEADER: Final = b"IHDR"
PALETTE_CHUNK: Final = b"PLTE"
DATA: Final = b"IDAT"
END: Final = b"IEND"


class Rgb(NamedTuple):
    red: int
    green: int
    blue: int


def indexed_png(palette: Sequence[Rgb], rows: Sequence[bytes]) -> bytes:
    """Colour type 3, bit depth 8, filter type 0 on every scanline, one IDAT.

    Raises ValueError on an empty image, a ragged row, a palette past PALETTE_LIMIT, or an index
    no palette entry covers. There is no tRNS chunk: the background is opaque, because a
    transparent diagram reads differently on a light and a dark viewer.
    """
    width, height = _size(rows)
    _check_palette(palette, rows)
    header = struct.pack(
        ">IIBBBBB", width, height, BIT_DEPTH, COLOUR_TYPE_INDEXED, 0, FILTER_NONE, 0
    )
    entries = b"".join(bytes(entry) for entry in palette)
    scanlines = b"".join(bytes((FILTER_NONE,)) + row for row in rows)
    return b"".join(
        (
            SIGNATURE,
            _chunk(HEADER, header),
            _chunk(PALETTE_CHUNK, entries),
            _chunk(DATA, zlib.compress(scanlines, COMPRESSION)),
            _chunk(END, b""),
        )
    )


def _size(rows: Sequence[bytes]) -> tuple[int, int]:
    if not rows or not rows[0]:
        raise ValueError("a PNG needs at least one pixel, and this image has no rows or no columns")
    width = len(rows[0])
    ragged = next((index for index, row in enumerate(rows) if len(row) != width), None)
    if ragged is not None:
        raise ValueError(
            f"row {ragged} is {len(rows[ragged])} pixels wide and row 0 is {width}; "
            f"every scanline of a PNG is the same width"
        )
    return width, len(rows)


def _check_palette(palette: Sequence[Rgb], rows: Sequence[bytes]) -> None:
    if not palette:
        raise ValueError("an indexed PNG needs at least one palette entry")
    if len(palette) > PALETTE_LIMIT:
        raise ValueError(
            f"{len(palette)} palette entries do not fit a {BIT_DEPTH}-bit index; "
            f"an indexed PNG holds at most {PALETTE_LIMIT}"
        )
    highest = max(max(row) for row in rows)
    if highest >= len(palette):
        raise ValueError(
            f"a pixel indexes palette entry {highest} and the palette has {len(palette)}; "
            f"every index must name a colour"
        )


def _chunk(kind: bytes, payload: bytes) -> bytes:
    return b"".join(
        (
            struct.pack(">I", len(payload)),
            kind,
            payload,
            struct.pack(">I", zlib.crc32(kind + payload)),
        )
    )
