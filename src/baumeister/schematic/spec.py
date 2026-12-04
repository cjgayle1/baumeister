"""The arithmetic Sponge Schematic v3 is made of.

Pure Python: no NBT library, no file handle, no `Grid`. The writer and the reader both stand on
these functions, so an off-by-one in the index formula or in a varint shift shows up here, in a
closed loop, rather than as a building that pastes one block out of place.

Coordinates are always relative to the schematic's own minimum corner, which is index (0, 0, 0).
World coordinates never reach this module.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final, NamedTuple

from baumeister.schematic.errors import MalformedSchematic, SchematicTooLarge

SCHEMATIC_VERSION: Final = 3
ROOT_KEY: Final = "Schematic"

MAX_DIMENSION: Final = 0xFFFF
MAX_VOLUME: Final = 1 << 24

VARINT_BITS: Final = 7
VARINT_MASK: Final = 0x7F
VARINT_CONTINUE: Final = 0x80
VARINT_MAX_BYTES: Final = 5

SHORT_RANGE: Final = 1 << 16
SHORT_MAX: Final = (1 << 15) - 1


class Size(NamedTuple):
    """Width (x), height (y), length (z): the three size fields, inclusive."""

    width: int
    height: int
    length: int

    @property
    def volume(self) -> int:
        return self.width * self.height * self.length


def index_of(x: int, y: int, z: int, size: Size) -> int:
    """The spec's order: `x + z * Width + y * Width * Length`.

    Coordinates are relative to the schematic's own corner, never world coordinates.
    """
    return x + z * size.width + y * size.width * size.length


def encode_varints(values: Iterable[int]) -> bytes:
    """Unsigned LEB128, seven bits a byte, high bit set while more follow."""
    out = bytearray()
    for value in values:
        remaining = value
        while True:
            chunk = remaining & VARINT_MASK
            remaining >>= VARINT_BITS
            if remaining:
                out.append(chunk | VARINT_CONTINUE)
                continue
            out.append(chunk)
            break
    return bytes(out)


def decode_varints(data: bytes, count: int) -> tuple[int, ...]:
    """Exactly `count` values and nothing left over.

    Raises MalformedSchematic on a truncated sequence, on a value that never terminates, and on
    trailing bytes, because each of those means the file disagrees with its own size fields.
    """
    values: list[int] = []
    at = 0
    while len(values) < count:
        if at == len(data):
            raise MalformedSchematic(
                f"a block array of {len(values)} values where its size fields call for {count}"
            )
        value = 0
        shift = 0
        read = 0
        while True:
            if at == len(data):
                raise MalformedSchematic(
                    f"a block array that ends inside the varint for value {len(values)}"
                )
            byte = data[at]
            at += 1
            read += 1
            value |= (byte & VARINT_MASK) << shift
            if not byte & VARINT_CONTINUE:
                break
            if read == VARINT_MAX_BYTES:
                raise MalformedSchematic(
                    f"a varint for value {len(values)} that is still not finished after "
                    f"{VARINT_MAX_BYTES} bytes, which no block index needs"
                )
            shift += VARINT_BITS
        values.append(value)
    if at != len(data):
        raise MalformedSchematic(
            f"a block array with {len(data) - at} bytes left over after its {count} values"
        )
    return tuple(values)


def to_nbt_short(value: int, axis: str) -> int:
    """The signed 16-bit value NBT holds for an unsigned size.

    The spec's size fields are unsigned shorts and NBT's Short is signed, so anything above
    32767 is written as its two's complement. `axis` names the dimension in the error.
    """
    if value < 1 or value > MAX_DIMENSION:
        raise SchematicTooLarge(
            f"the {axis} is {value}, and a Sponge v3 schematic holds 1 to {MAX_DIMENSION} "
            f"on each axis"
        )
    return value - SHORT_RANGE if value > SHORT_MAX else value


def from_nbt_short(value: int) -> int:
    """The inverse: `value & 0xFFFF`."""
    return value & MAX_DIMENSION
