"""The byte layout of an indexed PNG, field by field, as tests/test_schematic_nbt.py does for NBT.

The round trip here is labelled a round trip: our reader agreeing with our writer proves nothing
about the format. The independent reads are `file` in the plan's validation commands and a
browser in the manual steps.
"""

import struct
import zlib

import pytest

from baumeister.views.png import (
    BIT_DEPTH,
    COLOUR_TYPE_INDEXED,
    PALETTE_LIMIT,
    SIGNATURE,
    Rgb,
    indexed_png,
)

RED = Rgb(255, 0, 0)
GREEN = Rgb(0, 255, 0)
BLUE = Rgb(0, 0, 255)
PALETTE = (RED, GREEN, BLUE)
ROWS = (bytes((0, 1, 2, 0)), bytes((2, 2, 1, 0)), bytes((1, 0, 0, 1)))


def chunks(raw: bytes) -> list[tuple[bytes, bytes]]:
    """Every chunk as (kind, payload), checking each length and CRC on the way past."""
    assert raw[: len(SIGNATURE)] == SIGNATURE
    walked: list[tuple[bytes, bytes]] = []
    at = len(SIGNATURE)
    while at < len(raw):
        (length,) = struct.unpack(">I", raw[at : at + 4])
        kind = raw[at + 4 : at + 8]
        payload = raw[at + 8 : at + 8 + length]
        (crc,) = struct.unpack(">I", raw[at + 8 + length : at + 12 + length])
        assert crc == zlib.crc32(kind + payload), f"{kind!r} carries a wrong CRC"
        walked.append((kind, payload))
        at += 12 + length
    return walked


def test_the_chunks_are_the_four_an_indexed_png_needs_in_order() -> None:
    walked = chunks(indexed_png(PALETTE, ROWS))

    assert [kind for kind, _ in walked] == [b"IHDR", b"PLTE", b"IDAT", b"IEND"]
    assert len(walked[0][1]) == 13
    assert walked[1][1] == bytes((255, 0, 0, 0, 255, 0, 0, 0, 255))
    assert walked[3][1] == b""


def test_the_header_carries_the_size_and_the_indexed_mode() -> None:
    header = chunks(indexed_png(PALETTE, ROWS))[0][1]

    width, height, depth, colour, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", header
    )

    assert (width, height) == (4, 3)
    assert (depth, colour) == (BIT_DEPTH, COLOUR_TYPE_INDEXED)
    assert (compression, filtering, interlace) == (0, 0, 0)


def test_the_pixels_come_back_out_the_way_they_went_in() -> None:
    data = next(payload for kind, payload in chunks(indexed_png(PALETTE, ROWS)) if kind == b"IDAT")

    raw = zlib.decompress(data)
    width = len(ROWS[0])
    scanlines = [raw[at : at + width + 1] for at in range(0, len(raw), width + 1)]

    assert all(line[0] == 0 for line in scanlines)
    assert [line[1:] for line in scanlines] == list(ROWS)


def test_the_same_image_twice_is_the_same_bytes() -> None:
    assert indexed_png(PALETTE, ROWS) == indexed_png(PALETTE, ROWS)


def test_an_image_with_no_pixels_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one pixel"):
        indexed_png(PALETTE, ())
    with pytest.raises(ValueError, match="at least one pixel"):
        indexed_png(PALETTE, (b"",))


def test_a_ragged_row_is_refused() -> None:
    with pytest.raises(ValueError, match="same width"):
        indexed_png(PALETTE, (bytes((0, 1)), bytes((0,))))


def test_a_palette_past_the_index_width_is_refused() -> None:
    with pytest.raises(ValueError, match=str(PALETTE_LIMIT)):
        indexed_png((RED,) * (PALETTE_LIMIT + 1), ROWS)


def test_an_empty_palette_is_refused() -> None:
    with pytest.raises(ValueError, match="at least one palette entry"):
        indexed_png((), ROWS)


def test_an_index_no_colour_covers_is_refused() -> None:
    with pytest.raises(ValueError, match="must name a colour"):
        indexed_png((RED, GREEN), ROWS)
