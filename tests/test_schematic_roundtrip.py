"""The work order's done-condition: every fixture round-trips write, read, compare.

The comparison is an equality rather than a comparison up to translation, because `Offset` is
the grid's minimum corner and `placed()` puts it back (D-P4).
"""

from pathlib import Path

import pytest

from baumeister.schematic import Size, read_schematic, write_schematic
from fixtures.structures import (
    FIXTURES,
    WIDE_PALETTE,
    hollow_box,
    more_states_than_one_varint_byte,
    solid_cube,
)


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_every_fixture_round_trips_write_read_compare(tmp_path: Path, name: str) -> None:
    grid = FIXTURES[name]()

    read = read_schematic(write_schematic(tmp_path / "f.schem", grid))

    assert read.placed() == dict(grid.blocks())


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_every_fixture_keeps_its_size_and_its_corner(tmp_path: Path, name: str) -> None:
    grid = FIXTURES[name]()
    bounds = grid.bounds()
    assert bounds is not None

    read = read_schematic(write_schematic(tmp_path / "f.schem", grid))

    assert read.size == Size(*bounds.size)
    assert read.offset == bounds.min


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_every_fixture_writes_the_same_bytes_twice(tmp_path: Path, name: str) -> None:
    first = write_schematic(tmp_path / "first.schem", FIXTURES[name]())
    second = write_schematic(tmp_path / "second.schem", FIXTURES[name]())

    assert first.read_bytes() == second.read_bytes()


def test_a_solid_cube_carries_no_air_at_all(tmp_path: Path) -> None:
    read = read_schematic(write_schematic(tmp_path / "f.schem", solid_cube()))

    assert [str(state) for state in read.palette] == ["minecraft:stone"]


def test_a_hollow_box_carries_air_in_its_palette_and_not_in_its_blocks(tmp_path: Path) -> None:
    grid = hollow_box()
    read = read_schematic(write_schematic(tmp_path / "f.schem", grid))

    assert "minecraft:air" in [str(state) for state in read.palette]
    assert "minecraft:air" not in [str(state) for state in read.blocks.values()]
    assert len(read.blocks) == len(grid)


def test_the_wide_palette_fixture_really_does_push_past_one_varint_byte(tmp_path: Path) -> None:
    read = read_schematic(write_schematic(tmp_path / "f.schem", more_states_than_one_varint_byte()))

    assert len(read.palette) == WIDE_PALETTE
