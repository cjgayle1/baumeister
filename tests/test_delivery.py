from pathlib import Path

import pytest

from baumeister.block import BlockState
from baumeister.build import Build
from baumeister.delivery import Delivery, SchematicDelivery
from baumeister.grid import Grid
from baumeister.schematic import EmptySchematic, read_schematic, relative_cells, schematic_bytes

STONE = BlockState("stone")
PLANKS = BlockState("oak_planks")


def hut() -> Grid:
    grid = Grid()
    grid.fill(0, 0, 0, 2, 0, 2, STONE, label="floor")
    grid.set_block(1, 1, 1, PLANKS)
    return grid


def test_delivering_writes_the_schematic_bytes_to_the_target_and_returns_it(
    tmp_path: Path,
) -> None:
    build = Build.of(hut())
    target = tmp_path / "hut.schem"

    delivered = SchematicDelivery().deliver(build, target)

    assert delivered == target
    assert target.read_bytes() == schematic_bytes(build.grid)


def test_the_delivered_file_reads_back_as_the_grid(tmp_path: Path) -> None:
    build = Build.of(hut())

    read = read_schematic(SchematicDelivery().deliver(build, tmp_path / "hut.schem"))

    assert dict(read.blocks) == relative_cells(build.grid)


def test_the_name_is_passed_through_to_the_schematic(tmp_path: Path) -> None:
    build = Build.of(hut())

    delivered = SchematicDelivery(name="hut").deliver(build, tmp_path / "hut.schem")

    assert delivered.read_bytes() == schematic_bytes(build.grid, name="hut")
    assert read_schematic(delivered).name == "hut"


def test_the_grid_is_the_truth_for_state_not_the_events(tmp_path: Path) -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, STONE)
    build = Build.of(grid)
    grid.set_finalized(0, 0, 0, PLANKS)

    read = read_schematic(SchematicDelivery().deliver(build, tmp_path / "f.schem"))

    assert list(read.blocks.values()) == [PLANKS]
    assert build.events[0].state == STONE


def test_delivering_an_empty_build_raises_and_writes_nothing(tmp_path: Path) -> None:
    target = tmp_path / "empty.schem"

    with pytest.raises(EmptySchematic):
        SchematicDelivery().deliver(Build.of(Grid()), target)

    assert not target.exists()


def test_delivering_twice_yields_identical_files(tmp_path: Path) -> None:
    build = Build.of(hut())
    delivery = SchematicDelivery()

    first = delivery.deliver(build, tmp_path / "a.schem")
    second = delivery.deliver(build, tmp_path / "b.schem")

    assert first.read_bytes() == second.read_bytes()


def test_schematic_delivery_is_a_delivery(tmp_path: Path) -> None:
    delivery: Delivery = SchematicDelivery()

    assert delivery.deliver(Build.of(hut()), tmp_path / "hut.schem").exists()
