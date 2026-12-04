import shutil
from pathlib import Path

import pytest

from baumeister.block import BlockState
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.registry import Registry, default_registry
from baumeister.schematic import write_schematic
from fixtures.paste import (
    HANDSHAKE,
    PasteFailed,
    PasteSession,
    placement_state,
    with_finalized_doors,
)


class ScriptedConsole:
    """Answers each command from a script, and records what was sent."""

    def __init__(self, answers: dict[str, str]) -> None:
        self.answers = answers
        self.sent: list[str] = []

    def command(self, text: str) -> str:
        self.sent.append(text)
        return self.answers[text]


class PastingConsole(ScriptedConsole):
    """Answers every command a paste sends with success, and answers `//schem save` by saving
    `saved` under the requested name, as WorldEdit would."""

    ANSWERS = (
        ("forceload add", "Marked 1 chunk"),
        ("//pos1", "First position set"),
        ("//pos2", "Second position set"),
        ("//set air", "Operation completed"),
        ("/clearclipboard", "Clipboard cleared"),
        ("//schem load", "Loading schematic"),
        ("//size -c", "Size: 3"),
        ("//paste", "The clipboard has been pasted"),
        ("//copy", "4 blocks affected"),
        ("//schem save", "Saving schematic"),
    )

    def __init__(self, schematics: Path, saved: Path) -> None:
        super().__init__({})
        self.schematics = schematics
        self.saved = saved

    def command(self, text: str) -> str:
        self.sent.append(text)
        if text.startswith("//schem save"):
            shutil.copyfile(self.saved, self.schematics / text.split()[2])
        return next(answer for prefix, answer in self.ANSWERS if text.startswith(prefix))


@pytest.fixture
def registry() -> Registry:
    return default_registry()


def session(console: ScriptedConsole, registry: Registry, tmp_path: Path) -> PasteSession:
    return PasteSession(console, tmp_path, registry, lambda: "no logs")


def test_a_completed_fence_loses_every_side(registry: Registry) -> None:
    placed = placement_state(registry.state("oak_fence"), registry)

    assert str(placed) == "minecraft:oak_fence[waterlogged=false]"


def test_a_fence_claiming_a_side_loses_the_claim(registry: Registry) -> None:
    placed = placement_state(registry.state("oak_fence[north=true]"), registry)

    assert str(placed) == "minecraft:oak_fence[waterlogged=false]"


def test_stairs_keep_where_they_face_and_lose_their_shape(registry: Registry) -> None:
    placed = placement_state(registry.state("oak_stairs[facing=east,half=top]"), registry)

    assert placed.as_dict() == {"facing": "east", "half": "top", "waterlogged": "false"}


def test_a_wall_loses_its_sides_and_its_post(registry: Registry) -> None:
    placed = placement_state(registry.state("cobblestone_wall"), registry)

    assert placed.as_dict() == {"waterlogged": "false"}


def test_a_lower_door_half_keeps_every_property_hinge_included(registry: Registry) -> None:
    completed = registry.state("oak_door[facing=east,hinge=right,open=true]")

    assert placement_state(completed, registry) == completed


def test_an_upper_door_half_is_reduced_to_its_half(registry: Registry) -> None:
    completed = registry.state("iron_door[facing=east,half=upper,hinge=right]")

    placed = placement_state(completed, registry)

    assert str(placed) == "minecraft:iron_door[half=upper]"


def test_stone_is_unchanged(registry: Registry) -> None:
    assert placement_state(BlockState("stone"), registry) == BlockState("stone")


def test_open_sends_the_handshake_in_order(registry: Registry, tmp_path: Path) -> None:
    console = ScriptedConsole({command: f"{expected[0]}." for command, expected in HANDSHAKE})

    session(console, registry, tmp_path).open()

    assert console.sent == [command for command, _ in HANDSHAKE]


def test_open_accepts_side_effects_a_previous_session_already_switched_off(
    registry: Registry, tmp_path: Path
) -> None:
    answers = {command: f"{expected[0]}." for command, expected in HANDSHAKE}
    answers["//perf neighbors off"] = 'Side effect "Neighbors" is already Off'
    answers["//perf update off"] = 'Side effect "Update" is already Off'
    console = ScriptedConsole(answers)

    session(console, registry, tmp_path).open()

    assert console.sent == [command for command, _ in HANDSHAKE]


def test_open_stops_when_worldedit_does_not_switch_neighbours_off(
    registry: Registry, tmp_path: Path
) -> None:
    answers = {command: f"{expected[0]}." for command, expected in HANDSHAKE}
    answers["//perf neighbors off"] = "Unknown command"
    console = ScriptedConsole(answers)

    with pytest.raises(PasteFailed, match="//perf neighbors off"):
        session(console, registry, tmp_path).open()

    assert console.sent == [command for command, _ in HANDSHAKE[:3]]


def test_paste_schematic_copies_the_file_and_pastes_its_minimum_at_the_corner(
    registry: Registry, tmp_path: Path
) -> None:
    grid = Grid()
    grid.set_block(2, -1, 3, registry.state("stone"))
    grid.set_block(4, 0, 3, registry.state("oak_planks"))
    source = tmp_path / "elsewhere" / "final.schem"
    source.parent.mkdir()
    write_schematic(source, grid)
    schematics = tmp_path / "schematics"
    console = PastingConsole(schematics, source)

    read = PasteSession(console, schematics, registry, lambda: "no logs").paste_schematic(
        source, Cell(100, -60, 200), "gate"
    )

    assert (schematics / "gate.schem").read_bytes() == source.read_bytes()
    assert "//schem load gate.schem" in console.sent
    pos1 = console.sent.index("//pos1 98,-59,197")
    assert pos1 < console.sent.index("//paste")
    assert read.blocks == {
        Cell(0, 0, 0): registry.state("stone"),
        Cell(2, 1, 0): registry.state("oak_planks"),
    }


def test_paste_schematic_refuses_to_copy_a_file_onto_itself(
    registry: Registry, tmp_path: Path
) -> None:
    grid = Grid()
    grid.set_block(0, 0, 0, registry.state("stone"))
    source = tmp_path / "gate.schem"
    write_schematic(source, grid)
    console = PastingConsole(tmp_path, source)

    with pytest.raises(PasteFailed, match=r"gate\.schem"):
        session(console, registry, tmp_path).paste_schematic(source, Cell(0, 0, 0), "gate")

    assert console.sent == []


def test_with_finalized_doors_swaps_door_cells_only(registry: Registry) -> None:
    placed = Grid()
    placed.set_block(0, 0, 0, registry.state("oak_door[half=lower,facing=south]"))
    placed.set_block(0, 1, 0, registry.state("oak_door[half=upper,facing=south]"))
    placed.set_block(1, 0, 0, registry.state("oak_door[half=lower,facing=south]"))
    placed.set_block(1, 1, 0, registry.state("oak_door[half=upper,facing=south]"))
    placed.set_block(3, 0, 0, registry.state("oak_fence"))
    placed.set_block(4, 0, 0, registry.state("oak_fence"))
    finalized = finalize(placed)

    swapped = with_finalized_doors(placed, finalized, registry)

    assert len(swapped) == len(placed)
    for cell, state in placed.blocks():
        if state.name == "minecraft:oak_fence":
            assert swapped.get_block(*cell) == state
            assert finalized.get_block(*cell) != state
        else:
            assert swapped.get_block(*cell) == finalized.get_block(*cell)
            assert swapped.get_block(*cell).get("hinge") is not None
    assert {swapped.get_block(x, 1, 0).get("hinge") for x in (0, 1)} == {"left", "right"}


def test_with_finalized_doors_needs_the_door_in_the_finalized_grid(registry: Registry) -> None:
    placed = Grid()
    placed.set_block(0, 0, 0, registry.state("oak_door[half=lower,facing=south]"))

    with pytest.raises(PasteFailed, match=r"\(0, 0, 0\)"):
        with_finalized_doors(placed, Grid(), registry)
