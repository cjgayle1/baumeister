"""nbtlib, quarantined.

The only module in the repository that names nbtlib. Gzipped NBT bytes go in, a compound comes
out, and back; the tag types the writer and the reader build with are re-exported from here
rather than imported from the library a second time. So if nbtlib ever has to go (it is
unmaintained since 2022, it is untyped, and it drags numpy in) this is the module that changes.
"""

from __future__ import annotations

import gzip
import io
import struct
from typing import Final

from nbtlib import ByteArray, Compound, File, Int, IntArray, List, Short, String

from baumeister.schematic.errors import MalformedSchematic

__all__ = [
    "BYTEORDER",
    "COMPRESSION",
    "GZIP_MTIME",
    "ByteArray",
    "Compound",
    "Int",
    "IntArray",
    "List",
    "Short",
    "String",
    "dump",
    "load",
]

BYTEORDER: Final = "big"
GZIP_MTIME: Final = 0
COMPRESSION: Final = 6

BAD_INPUT: Final = (OSError, TypeError, ValueError, EOFError, LookupError, struct.error)


def dump(root: Compound) -> bytes:
    """The root compound as gzipped big-endian NBT, byte-deterministic.

    nbtlib's `File.save` goes through `gzip.open`, which stamps the current time into the gzip
    header, so the same grid would write different bytes every run. The member is built here
    with `mtime=0` and a fixed compression level instead.
    """
    tags = io.BytesIO()
    File(root).write(tags, byteorder=BYTEORDER)  # pyright: ignore[reportUnknownMemberType]
    member = io.BytesIO()
    with gzip.GzipFile(
        fileobj=member, mode="wb", compresslevel=COMPRESSION, mtime=GZIP_MTIME
    ) as handle:
        handle.write(tags.getvalue())
    return member.getvalue()


def load(raw: bytes) -> Compound:
    """The inverse. Raises MalformedSchematic when the bytes are not gzipped NBT.

    Catching is wide on purpose: nbtlib answers bad input with BadGzipFile, TypeError,
    ValueError, EOFError, KeyError or struct.error depending on where it gave up, and every one
    of them means the same thing to the person holding the file. Truncated NBT does not always
    raise, which is why the reader's real defence is its required-key checks, not this handler.
    """
    try:
        parsed = File.parse(  # pyright: ignore[reportUnknownMemberType]
            io.BytesIO(gzip.decompress(raw)), byteorder=BYTEORDER
        )
    except BAD_INPUT as error:
        raise MalformedSchematic(
            f"bytes that are not gzipped NBT ({type(error).__name__}: {error})"
        ) from error
    return parsed
