import pytest

from baumeister.schematic import MAX_DIMENSION, MalformedSchematic, SchematicTooLarge, Size
from baumeister.schematic.spec import (
    VARINT_MAX_BYTES,
    decode_varints,
    encode_varints,
    from_nbt_short,
    index_of,
    to_nbt_short,
)

KNOWN = {0: b"\x00", 1: b"\x01", 127: b"\x7f", 128: b"\x80\x01", 300: b"\xac\x02"}


@pytest.mark.parametrize(("value", "encoded"), sorted(KNOWN.items()))
def test_the_known_varint_encodings_are_what_the_format_says(value: int, encoded: bytes) -> None:
    assert encode_varints([value]) == encoded


@pytest.mark.parametrize("value", range(301))
def test_every_small_value_round_trips(value: int) -> None:
    assert decode_varints(encode_varints([value]), 1) == (value,)


def test_a_sequence_encodes_to_the_concatenation_of_its_members() -> None:
    values = (0, 127, 128, 300, 65535)

    assert encode_varints(values) == b"".join(encode_varints([value]) for value in values)
    assert decode_varints(encode_varints(values), len(values)) == values


def test_the_empty_sequence_is_empty_bytes() -> None:
    assert encode_varints([]) == b""
    assert decode_varints(b"", 0) == ()


def test_a_truncated_final_value_is_refused() -> None:
    with pytest.raises(MalformedSchematic, match="ends inside the varint for value 1"):
        decode_varints(b"\x01\x80", 2)


def test_too_few_values_are_refused_naming_both_counts() -> None:
    with pytest.raises(MalformedSchematic, match="2 values where its size fields call for 4"):
        decode_varints(encode_varints([1, 2]), 4)


def test_trailing_bytes_after_the_last_value_are_refused() -> None:
    with pytest.raises(MalformedSchematic, match="1 bytes left over"):
        decode_varints(encode_varints([1, 2]) + b"\x03", 2)


def test_a_varint_whose_continuation_bit_never_clears_is_refused() -> None:
    with pytest.raises(MalformedSchematic, match=f"not finished after {VARINT_MAX_BYTES} bytes"):
        decode_varints(b"\x80" * (VARINT_MAX_BYTES + 1), 1)


def test_the_corner_is_index_zero() -> None:
    assert index_of(0, 0, 0, Size(3, 4, 5)) == 0


def test_each_axis_moves_by_its_own_stride() -> None:
    size = Size(3, 4, 5)

    assert index_of(1, 0, 0, size) == 1
    assert index_of(0, 0, 1, size) == size.width
    assert index_of(0, 1, 0, size) == size.width * size.length


def test_the_last_cell_is_one_before_the_volume() -> None:
    size = Size(3, 4, 5)

    assert index_of(2, 3, 4, size) == size.volume - 1


def test_a_full_sweep_covers_every_index_exactly_once() -> None:
    size = Size(3, 4, 5)

    swept = [
        index_of(x, y, z, size)
        for y in range(size.height)
        for z in range(size.length)
        for x in range(size.width)
    ]

    assert swept == list(range(size.volume))


@pytest.mark.parametrize("size", [Size(1, 7, 1), Size(1, 1, 7), Size(7, 1, 1)])
def test_a_flat_size_still_sweeps_every_index_once(size: Size) -> None:
    swept = {
        index_of(x, y, z, size)
        for y in range(size.height)
        for z in range(size.length)
        for x in range(size.width)
    }

    assert swept == set(range(size.volume))


@pytest.mark.parametrize(
    ("value", "written"), [(1, 1), (32767, 32767), (32768, -32768), (65535, -1)]
)
def test_an_unsigned_size_is_written_as_the_short_nbt_holds(value: int, written: int) -> None:
    assert to_nbt_short(value, "width") == written
    assert from_nbt_short(written) == value


@pytest.mark.parametrize("value", [0, -1, MAX_DIMENSION + 1])
def test_a_dimension_the_format_cannot_hold_is_refused_naming_the_axis(value: int) -> None:
    with pytest.raises(SchematicTooLarge, match="the height is"):
        to_nbt_short(value, "height")
