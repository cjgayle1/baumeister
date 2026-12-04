import gzip
from collections.abc import Iterable, Mapping
from typing import cast

import pytest
from nbtlib import ByteArray, Compound, Int, IntArray, Short, String

from baumeister.schematic import MalformedSchematic
from baumeister.schematic.nbt import GZIP_MTIME, dump, load

GZIP_MAGIC = b"\x1f\x8b"
MTIME_BYTES = slice(4, 8)


def tags(value: object) -> Mapping[str, object]:
    """nbtlib is untyped, so every read out of a parsed compound is a cast."""
    return cast(Mapping[str, object], value)


def numbers(value: object) -> list[int]:
    return [int(entry) for entry in cast(Iterable[int], value)]


def sample() -> Compound:
    return Compound(
        {
            "Schematic": Compound(
                {
                    "Version": Int(3),
                    "Width": Short(3),
                    "Offset": IntArray([10, 64, -5]),
                    "Metadata": Compound({"Name": String("cube")}),
                    "Blocks": Compound(
                        {
                            "Palette": Compound({"minecraft:stone": Int(0)}),
                            "Data": ByteArray([0, 1, -1]),
                        }
                    ),
                }
            )
        }
    )


def test_every_tag_the_writer_uses_survives_the_round_trip() -> None:
    read = tags(tags(load(dump(sample())))["Schematic"])
    blocks = tags(read["Blocks"])

    assert read["Version"] == 3
    assert read["Width"] == 3
    assert numbers(read["Offset"]) == [10, 64, -5]
    assert tags(read["Metadata"])["Name"] == "cube"
    assert dict(tags(blocks["Palette"])) == {"minecraft:stone": 0}
    assert numbers(blocks["Data"]) == [0, 1, -1]


def test_the_same_compound_twice_gives_identical_bytes() -> None:
    assert dump(sample()) == dump(sample())


def test_the_bytes_are_a_gzip_member_whose_mtime_is_zero() -> None:
    """The one test that catches a return to `File.save`, which stamps the clock and kills
    determinism."""
    raw = dump(sample())

    assert raw.startswith(GZIP_MAGIC)
    assert raw[MTIME_BYTES] == GZIP_MTIME.to_bytes(4, "little")


def test_bytes_that_are_not_gzipped_are_refused() -> None:
    with pytest.raises(MalformedSchematic, match="not gzipped NBT"):
        load(b"not a schematic at all")


def test_gzipped_bytes_that_are_not_nbt_are_refused() -> None:
    with pytest.raises(MalformedSchematic, match="not gzipped NBT"):
        load(gzip.compress(b"{}"))


def test_truncated_nbt_parses_without_raising_which_is_why_the_reader_checks_keys() -> None:
    assert dict(tags(load(gzip.compress(b"\x0a\x00\x00\x01")))) == {"": 0}
