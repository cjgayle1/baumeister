"""The strict half.

Every malformed fixture starts from a real file this step wrote and edits one thing, so the
fixtures cannot drift away from the format the way a hand-built compound would.
"""

import gzip
from collections.abc import Callable, MutableMapping
from pathlib import Path
from typing import cast

import pytest

from baumeister.block import BlockState
from baumeister.drop import DATA_VERSION
from baumeister.grid import Cell, Grid
from baumeister.schematic import MalformedSchematic, Size, read_schematic, write_schematic
from baumeister.schematic.nbt import ByteArray, Compound, Int, IntArray, List, String, dump, load
from baumeister.schematic.reader import parse_schematic

STONE = BlockState("stone")
OAK = BlockState("oak_planks")

CORNER = (10, 64, -5)
EDGE = 3

Change = Callable[[MutableMapping[str, object]], None]


def tags(value: object) -> MutableMapping[str, object]:
    """nbtlib is untyped, so every read out of a parsed compound is a cast."""
    return cast(MutableMapping[str, object], value)


def grid() -> Grid:
    built = Grid()
    x, y, z = CORNER
    built.fill(x, y, z, x + EDGE - 1, y + EDGE - 1, z + EDGE - 1, STONE)
    built.set_block(x + 1, y + 1, z + 1, OAK)
    return built


def written(tmp_path: Path, *, name: str | None = None) -> Path:
    return write_schematic(tmp_path / "f.schem", grid(), name=name)


def rewrite(path: Path, change: Change) -> Path:
    """Reads the file back as tags, edits one thing, and writes it out again."""
    root = load(path.read_bytes())
    change(tags(tags(root)["Schematic"]))
    path.write_bytes(dump(root))
    return path


def dropping(key: str) -> Change:
    def change(schematic: MutableMapping[str, object]) -> None:
        del schematic[key]

    return change


def dropping_from_blocks(key: str) -> Change:
    def change(schematic: MutableMapping[str, object]) -> None:
        del tags(schematic["Blocks"])[key]

    return change


def data_bytes(schematic: MutableMapping[str, object]) -> list[int]:
    return [int(byte) for byte in cast(list[int], tags(schematic["Blocks"])["Data"])]


def test_a_file_this_step_wrote_reads_back_whole(tmp_path: Path) -> None:
    read = read_schematic(written(tmp_path, name="cube"))

    assert read.data_version == DATA_VERSION
    assert read.size == Size(EDGE, EDGE, EDGE)
    assert read.offset == Cell(*CORNER)
    assert read.name == "cube"
    assert sorted(str(state) for state in read.palette) == [
        "minecraft:oak_planks",
        "minecraft:stone",
    ]


def test_a_file_with_no_name_reports_none(tmp_path: Path) -> None:
    assert read_schematic(written(tmp_path)).name is None


def test_parse_schematic_reads_the_same_bytes_from_memory(tmp_path: Path) -> None:
    path = written(tmp_path, name="cube")

    assert parse_schematic(path.read_bytes()) == read_schematic(path)


def test_placed_puts_the_blocks_where_a_paste_at_the_origin_would(tmp_path: Path) -> None:
    built = grid()
    read = read_schematic(write_schematic(tmp_path / "f.schem", built))

    assert read.placed() == dict(built.blocks())


def test_placed_at_an_origin_moves_the_whole_structure_rigidly(tmp_path: Path) -> None:
    built = grid()
    read = read_schematic(write_schematic(tmp_path / "f.schem", built))

    moved = read.placed(Cell(100, 0, -100))

    assert moved == {
        Cell(cell.x + 100, cell.y, cell.z - 100): state for cell, state in built.blocks()
    }


def test_bytes_that_are_not_gzipped_are_refused_naming_the_file(tmp_path: Path) -> None:
    path = tmp_path / "f.schem"
    path.write_bytes(b"not a schematic at all")

    with pytest.raises(MalformedSchematic, match=str(path)):
        read_schematic(path)


def test_gzipped_bytes_that_are_not_nbt_are_refused(tmp_path: Path) -> None:
    path = tmp_path / "f.schem"
    path.write_bytes(gzip.compress(b"{}"))

    with pytest.raises(MalformedSchematic, match="not gzipped NBT"):
        read_schematic(path)


def test_a_file_that_is_not_there_is_refused_naming_it(tmp_path: Path) -> None:
    with pytest.raises(MalformedSchematic, match="nothing readable"):
        read_schematic(tmp_path / "missing.schem")


def test_a_root_with_no_schematic_compound_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "f.schem"
    path.write_bytes(dump(Compound({"Other": Compound({"Version": Int(3)})})))

    with pytest.raises(MalformedSchematic, match="no Schematic"):
        read_schematic(path)


def test_a_version_that_is_not_three_is_refused_by_name(tmp_path: Path) -> None:
    def to_v2(schematic: MutableMapping[str, object]) -> None:
        schematic["Version"] = Int(2)

    path = rewrite(written(tmp_path), to_v2)

    with pytest.raises(MalformedSchematic, match="Version 2"):
        read_schematic(path)


@pytest.mark.parametrize("key", ["Version", "DataVersion", "Width", "Height", "Length", "Blocks"])
def test_a_missing_required_key_is_refused_by_name(tmp_path: Path, key: str) -> None:
    path = rewrite(written(tmp_path), dropping(key))

    with pytest.raises(MalformedSchematic, match=f"no {key}"):
        read_schematic(path)


@pytest.mark.parametrize("key", ["Palette", "Data"])
def test_a_missing_key_inside_blocks_is_refused_by_name(tmp_path: Path, key: str) -> None:
    path = rewrite(written(tmp_path), dropping_from_blocks(key))

    with pytest.raises(MalformedSchematic, match=f"no {key}"):
        read_schematic(path)


def test_a_palette_with_a_gap_in_its_indices_is_refused_naming_the_gap(tmp_path: Path) -> None:
    def gap(schematic: MutableMapping[str, object]) -> None:
        blocks = tags(schematic["Blocks"])
        blocks["Palette"] = Compound(
            {"minecraft:air": Int(0), "minecraft:oak_planks": Int(1), "minecraft:stone": Int(3)}
        )

    path = rewrite(written(tmp_path), gap)

    with pytest.raises(MalformedSchematic, match="no index 2"):
        read_schematic(path)


def test_a_palette_with_two_keys_on_one_index_is_refused(tmp_path: Path) -> None:
    def shared(schematic: MutableMapping[str, object]) -> None:
        blocks = tags(schematic["Blocks"])
        blocks["Palette"] = Compound({"minecraft:oak_planks": Int(0), "minecraft:stone": Int(0)})

    path = rewrite(written(tmp_path), shared)

    with pytest.raises(MalformedSchematic, match="sharing"):
        read_schematic(path)


def test_a_palette_key_that_is_not_a_block_state_is_refused(tmp_path: Path) -> None:
    def broken(schematic: MutableMapping[str, object]) -> None:
        blocks = tags(schematic["Blocks"])
        blocks["Palette"] = Compound({"minecraft:stone[": Int(0), "minecraft:oak_planks": Int(1)})

    path = rewrite(written(tmp_path), broken)

    with pytest.raises(MalformedSchematic, match="not closed"):
        read_schematic(path)


def test_a_data_array_one_entry_short_is_refused(tmp_path: Path) -> None:
    def shorten(schematic: MutableMapping[str, object]) -> None:
        tags(schematic["Blocks"])["Data"] = ByteArray(data_bytes(schematic)[:-1])

    path = rewrite(written(tmp_path), shorten)

    with pytest.raises(MalformedSchematic, match="size fields call for"):
        read_schematic(path)


def test_a_data_array_one_entry_long_is_refused(tmp_path: Path) -> None:
    def lengthen(schematic: MutableMapping[str, object]) -> None:
        tags(schematic["Blocks"])["Data"] = ByteArray([*data_bytes(schematic), 0])

    path = rewrite(written(tmp_path), lengthen)

    with pytest.raises(MalformedSchematic, match="left over"):
        read_schematic(path)


def test_an_index_the_palette_does_not_have_is_refused(tmp_path: Path) -> None:
    def past_the_end(schematic: MutableMapping[str, object]) -> None:
        values = data_bytes(schematic)
        values[0] = 9
        tags(schematic["Blocks"])["Data"] = ByteArray(values)

    path = rewrite(written(tmp_path), past_the_end)

    with pytest.raises(MalformedSchematic, match="palette index 9"):
        read_schematic(path)


def test_a_data_array_in_the_wrong_tag_is_refused_rather_than_masked(tmp_path: Path) -> None:
    def as_int_array(schematic: MutableMapping[str, object]) -> None:
        tags(schematic["Blocks"])["Data"] = IntArray(data_bytes(schematic))

    path = rewrite(written(tmp_path), as_int_array)

    with pytest.raises(MalformedSchematic, match="byte array"):
        read_schematic(path)


def test_an_offset_that_is_not_three_values_is_refused(tmp_path: Path) -> None:
    def two(schematic: MutableMapping[str, object]) -> None:
        schematic["Offset"] = IntArray([1, 2])

    path = rewrite(written(tmp_path), two)

    with pytest.raises(MalformedSchematic, match="Offset of 2 values"):
        read_schematic(path)


def test_a_missing_offset_is_the_origin_because_the_spec_says_so(tmp_path: Path) -> None:
    path = rewrite(written(tmp_path), dropping("Offset"))

    assert read_schematic(path).offset == Cell(0, 0, 0)


def worldedit_extras(schematic: MutableMapping[str, object]) -> None:
    """The keys a WorldEdit save carries and a building never uses."""
    schematic["Biomes"] = Compound(
        {"Palette": Compound({"minecraft:plains": Int(0)}), "Data": ByteArray([0])}
    )
    schematic["Entities"] = List[Compound](
        [Compound({"Id": String("minecraft:bat"), "Pos": IntArray([0, 0, 0])})]
    )
    schematic["BlockEntities"] = List[Compound](
        [Compound({"Id": String("minecraft:chest"), "Pos": IntArray([0, 0, 0])})]
    )
    schematic["Metadata"] = Compound(
        {"Name": String("cube"), "Date": String("1700000000"), "Author": String("somebody")}
    )


def test_a_file_carrying_everything_worldedit_writes_reads_without_complaint(
    tmp_path: Path,
) -> None:
    plain = read_schematic(written(tmp_path, name="cube"))
    decorated = read_schematic(rewrite(written(tmp_path, name="cube"), worldedit_extras))

    assert decorated.blocks == plain.blocks
    assert decorated.name == "cube"
    assert decorated.size == plain.size
    assert decorated.offset == plain.offset


def test_a_foreign_data_version_is_reported_rather_than_refused(tmp_path: Path) -> None:
    def newer(schematic: MutableMapping[str, object]) -> None:
        schematic["DataVersion"] = Int(5023)

    read = read_schematic(rewrite(written(tmp_path), newer))

    assert read.data_version == 5023
    assert read.data_version != DATA_VERSION
