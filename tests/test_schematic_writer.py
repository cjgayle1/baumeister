"""The file, opened with nbtlib directly rather than with our reader.

The two halves of this step must not be able to agree with each other about a mistake, so
nothing here imports `read_schematic`.
"""

import gzip
import io
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import cast

import nbtlib
import pytest

from baumeister.block import BlockState
from baumeister.drop import DATA_VERSION
from baumeister.grid import Grid
from baumeister.schematic import (
    MAX_VOLUME,
    EmptySchematic,
    SchematicTooLarge,
    Size,
    relative_cells,
    schematic_bytes,
    write_schematic,
)
from baumeister.schematic.spec import decode_varints, index_of

STONE = BlockState("stone")
OAK = BlockState("oak_planks")
AIR_NAME = "minecraft:air"

CORNER = (10, 64, -5)


def tags(value: object) -> Mapping[str, object]:
    """nbtlib is untyped, so every read out of a parsed compound is a cast."""
    return cast(Mapping[str, object], value)


def numbers(value: object) -> list[int]:
    return [int(entry) for entry in cast(Iterable[int], value)]


def solid(size: int = 3, state: BlockState = STONE) -> Grid:
    grid = Grid()
    x, y, z = CORNER
    grid.fill(x, y, z, x + size - 1, y + size - 1, z + size - 1, state)
    return grid


def hollow(size: int = 3) -> Grid:
    grid = solid(size)
    x, y, z = CORNER
    grid.set_block(x + 1, y + 1, z + 1, BlockState("air"))
    return grid


def schematic(grid: Grid, *, name: str | None = None) -> Mapping[str, object]:
    unpacked = io.BytesIO(gzip.decompress(schematic_bytes(grid, name=name)))
    parsed = nbtlib.File.parse(unpacked)  # pyright: ignore[reportUnknownMemberType]
    return tags(tags(parsed)["Schematic"])


def palette_of(compound: Mapping[str, object]) -> dict[str, int]:
    blocks = tags(compound["Blocks"])
    return {key: int(cast(int, value)) for key, value in tags(blocks["Palette"]).items()}


def indices_of(compound: Mapping[str, object], size: Size) -> tuple[int, ...]:
    blocks = tags(compound["Blocks"])
    signed = numbers(blocks["Data"])
    return decode_varints(bytes(byte & 0xFF for byte in signed), size.volume)


def size_of(compound: Mapping[str, object]) -> Size:
    return Size(
        width=int(cast(int, compound["Width"])),
        height=int(cast(int, compound["Height"])),
        length=int(cast(int, compound["Length"])),
    )


def test_the_header_says_sponge_v3_for_the_pinned_drop() -> None:
    read = schematic(solid())

    assert read["Version"] == 3
    assert read["DataVersion"] == DATA_VERSION


def test_the_sizes_are_the_bounds_and_the_offset_is_the_minimum_corner() -> None:
    read = schematic(solid(4))

    assert size_of(read) == Size(4, 4, 4)
    assert numbers(read["Offset"]) == list(CORNER)


def test_a_solid_box_carries_no_air_in_its_palette() -> None:
    assert palette_of(schematic(solid())) == {"minecraft:stone": 0}


def test_a_box_with_a_hole_carries_air_and_gives_it_no_special_index() -> None:
    assert palette_of(schematic(hollow())) == {AIR_NAME: 0, "minecraft:stone": 1}


def test_the_palette_is_sorted_and_contiguous_from_zero() -> None:
    grid = solid()
    x, y, z = CORNER
    grid.set_block(x, y, z, OAK)
    grid.set_block(x + 1, y, z, BlockState("glass"))

    palette = palette_of(schematic(grid))

    assert sorted(palette) == list(palette)
    assert list(palette.values()) == list(range(len(palette)))


def test_the_data_array_holds_one_entry_for_every_cell_in_the_box() -> None:
    read = schematic(hollow(5))

    assert len(indices_of(read, size_of(read))) == size_of(read).volume


def test_a_chosen_block_lands_at_the_index_the_formula_names() -> None:
    grid = solid(4)
    x, y, z = CORNER
    grid.set_block(x + 2, y + 3, z + 1, OAK)

    read = schematic(grid)
    size = size_of(read)
    palette = palette_of(read)

    at = index_of(2, 3, 1, size)
    assert indices_of(read, size)[at] == palette[str(OAK)]


def test_the_hole_in_a_box_is_written_as_air_at_its_own_index() -> None:
    read = schematic(hollow())
    size = size_of(read)

    assert indices_of(read, size)[index_of(1, 1, 1, size)] == palette_of(read)[AIR_NAME]


def test_the_same_grid_written_twice_gives_identical_bytes() -> None:
    assert schematic_bytes(hollow(4)) == schematic_bytes(hollow(4))


def test_two_grids_with_the_same_cells_in_a_different_order_give_identical_bytes() -> None:
    """The test the sorted palette earns (D-P5)."""
    forwards = Grid()
    backwards = Grid()
    cells = [(x, y, z) for x in range(3) for y in range(3) for z in range(3)]
    states = {cell: (STONE if sum(cell) % 2 else OAK) for cell in cells}
    for cell in cells:
        forwards.set_block(*cell, states[cell])
    for cell in reversed(cells):
        backwards.set_block(*cell, states[cell])

    assert schematic_bytes(forwards) == schematic_bytes(backwards)


def test_metadata_carries_a_name_when_one_is_given() -> None:
    assert tags(schematic(solid(), name="tower")["Metadata"])["Name"] == "tower"


def test_metadata_is_empty_when_no_name_is_given() -> None:
    assert dict(tags(schematic(solid())["Metadata"])) == {}


@pytest.mark.parametrize("name", [None, "tower"])
def test_no_date_is_ever_written_because_it_would_read_the_clock(name: str | None) -> None:
    assert "Date" not in tags(schematic(solid(), name=name)["Metadata"])


def test_block_entities_are_omitted_rather_than_written_empty() -> None:
    assert "BlockEntities" not in schematic(solid())


def test_a_state_the_drop_has_never_heard_of_is_written_verbatim() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, BlockState.parse("not_a_real_block[weird=yes]"))

    assert palette_of(schematic(grid)) == {"minecraft:not_a_real_block[weird=yes]": 0}


def test_a_grid_with_nothing_placed_is_refused() -> None:
    with pytest.raises(EmptySchematic, match="nothing is placed"):
        schematic_bytes(Grid())


def test_a_grid_whose_only_write_was_air_is_refused_too() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, BlockState("air"))

    with pytest.raises(EmptySchematic, match="nothing is placed"):
        schematic_bytes(grid)


def test_relative_cells_refuses_an_empty_grid_because_it_has_no_corner() -> None:
    with pytest.raises(EmptySchematic):
        relative_cells(Grid())


def test_relative_cells_keys_from_the_minimum_corner() -> None:
    grid = Grid()
    grid.set_block(10, 64, -5, STONE)
    grid.set_block(12, 66, -3, OAK)

    assert relative_cells(grid) == {(0, 0, 0): STONE, (2, 2, 2): OAK}


def test_an_axis_past_the_formats_limit_is_refused_naming_the_axis() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    grid.set_block(70000, 0, 0, STONE)

    with pytest.raises(SchematicTooLarge, match="the width is 70001"):
        schematic_bytes(grid)


def test_a_volume_past_the_ceiling_is_refused_naming_the_bounds() -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    grid.set_block(299, 299, 299, STONE)

    with pytest.raises(SchematicTooLarge, match=f"ceiling of {MAX_VOLUME}"):
        schematic_bytes(grid)


def test_write_schematic_returns_the_path_it_wrote_and_the_file_is_gzip(tmp_path: Path) -> None:
    path = write_schematic(tmp_path / "cube.schem", solid())

    assert path == tmp_path / "cube.schem"
    assert path.read_bytes().startswith(b"\x1f\x8b")
    assert path.read_bytes() == schematic_bytes(solid())
