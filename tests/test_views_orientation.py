"""The requirement in one file: a reader of `query plan` can say which cell holds the odd one out.

Everything here is a synthetic grid or a hand-built projection. The gate fixtures are the exam and
this module is the instrument, so no test opens the defect twin, names a planted defect's cell or
asserts a defect is visible (`tests/test_gate_p2.py`). The refinement invariant runs over the hut
and `gate_p1`, which are not the exam.
"""

from collections.abc import Callable, Sequence

from baumeister.block import BlockState
from baumeister.grid import Grid
from baumeister.views import (
    ALPHABET,
    COUNT_COLUMN,
    LEGEND,
    LEGEND_COLLAPSED,
    LEGEND_ORIENTED,
    LETTER_CEILING,
    OVERFLOW_CHARACTER,
    Projection,
    Side,
    elevation,
    plan,
    shown_state,
)

GridFactory = Callable[[str], Grid]

ODD = 2
"""Which of the five stairs faces the other way."""

CEILING_NAMES = LETTER_CEILING // 2
"""Names enough to pass LETTER_CEILING shown states at two facings each."""


def stair(facing: str) -> BlockState:
    return BlockState("spruce_stairs", (("facing", facing), ("half", "bottom")))


def row_of(states: Sequence[BlockState]) -> Grid:
    """One east-west course, one block a cell, at y 0."""
    grid = Grid()
    for x, state in enumerate(states):
        grid.set_block(x, 0, 0, state)
    return grid


def flat(states: Sequence[BlockState]) -> Projection:
    """One row of cells in a projection nothing else has to be true of."""
    return Projection(
        name="plan_y00",
        cells=(tuple(states),),
        columns=tuple(range(len(states))),
        rows=(0,),
        horizontal="x east",
        vertical="z south",
    )


def drawn_rows(text: str) -> list[str]:
    """The character rows of a drawing, without their coordinate gutters.

    Found rather than indexed: the ruler is one line per digit of the widest column, so a drawing
    62 cells across and one 620 cells across put their first row on different lines.
    """
    body = text.split("\n\n")[1]
    return [line.split()[1] for line in body.splitlines() if line[0].isdigit()]


def legend_rows(text: str) -> list[str]:
    return [line for line in text.splitlines() if "minecraft:" in line]


def legend_row(letter: str, name: str, count: int, widest: int = 0) -> str:
    """One legend row as `as_text` lays it out: the letter, the key padded to the widest, the
    count right-aligned in its shared column."""
    return f"  {letter}  {name:<{max(widest, len(name))}}{count:>{COUNT_COLUMN}d}"


def test_one_stair_facing_the_other_way_is_a_different_letter_in_a_nameable_cell() -> None:
    """The requirement. Four south and one north, and the reader can say which column."""
    facings = ["south"] * 5
    facings[ODD] = "north"

    text = plan(row_of([stair(facing) for facing in facings]), 0).as_text()

    (drawn,) = drawn_rows(text)
    assert drawn == "bbabb"
    assert drawn.index("a") == ODD
    assert legend_rows(text) == [
        legend_row("a", "minecraft:spruce_stairs[facing=north,half=bottom]", 1),
        legend_row("b", "minecraft:spruce_stairs[facing=south,half=bottom]", 4),
    ]


def test_the_legend_header_names_the_properties_the_letters_distinguish() -> None:
    text = plan(row_of([stair("south")] * 5), 0).as_text()

    assert LEGEND_ORIENTED in text.splitlines()
    assert "facing" in LEGEND_ORIENTED
    assert "half" in LEGEND_ORIENTED


def test_a_row_all_facing_one_way_is_one_letter_and_one_legend_row() -> None:
    text = plan(row_of([stair("south")] * 5), 0).as_text()

    assert drawn_rows(text) == ["aaaaa"]
    assert legend_rows(text) == [
        legend_row("a", "minecraft:spruce_stairs[facing=south,half=bottom]", 5)
    ]


def test_a_legend_row_is_a_block_state_a_blueprint_could_be_handed() -> None:
    """DP7: one syntax for a block state everywhere in the product."""
    text = plan(row_of([stair("north")]), 0).as_text()

    written = legend_rows(text)[0].split()[1]

    assert BlockState.parse(written) == stair("north")


def test_a_drawing_of_blocks_that_point_nowhere_keeps_the_bare_legend() -> None:
    plain = [BlockState("cobblestone"), BlockState("oak_planks"), BlockState("cobblestone")]

    text = plan(row_of(plain), 0).as_text()

    assert LEGEND in text.splitlines()
    assert LEGEND_ORIENTED not in text.splitlines()
    assert drawn_rows(text) == ["aba"]
    widest = len("minecraft:cobblestone")
    assert legend_rows(text) == [
        legend_row("a", "minecraft:cobblestone", 2, widest),
        legend_row("b", "minecraft:oak_planks", 1, widest),
    ]


def test_the_value_decides_whether_half_and_type_are_orientations() -> None:
    """A door's half is upper or lower and a chest's type is single, left or right; neither is
    an orientation, and the value on the state settles it without asking the registry."""
    door = BlockState("oak_door", (("facing", "north"), ("half", "upper"), ("hinge", "left")))
    chest = BlockState("chest", (("facing", "north"), ("type", "left")))
    stairs = BlockState("oak_stairs", (("facing", "east"), ("half", "top"), ("shape", "straight")))
    slab = BlockState("oak_slab", (("type", "double"), ("waterlogged", "false")))

    assert shown_state(door) == "minecraft:oak_door[facing=north]"
    assert shown_state(chest) == "minecraft:chest[facing=north]"
    assert shown_state(stairs) == "minecraft:oak_stairs[facing=east,half=top]"
    assert shown_state(slab) == "minecraft:oak_slab[type=double]"


def test_a_block_carrying_none_of_the_shown_properties_is_its_own_name() -> None:
    assert shown_state(BlockState("oak_planks")) == "minecraft:oak_planks"
    assert shown_state(BlockState("oak_fence", (("north", "true"), ("waterlogged", "false")))) == (
        "minecraft:oak_fence"
    )


def test_an_axis_and_a_face_are_orientations_too() -> None:
    log = BlockState("oak_log", (("axis", "z"),))
    button = BlockState("stone_button", (("face", "wall"), ("facing", "north"), ("powered", "f")))

    assert shown_state(log) == "minecraft:oak_log[axis=z]"
    assert shown_state(button) == "minecraft:stone_button[face=wall,facing=north]"


def test_the_letters_refine_the_materials_and_never_cross_them(
    fixture_grid: GridFactory,
) -> None:
    """The invariant behind a regenerated golden: no cell changed which block it draws."""
    for name in ("hut", "gate_p1"):
        grid = fixture_grid(name)
        drawings = [plan(grid, 1), *(elevation(grid, side) for side in Side)]

        for drawn in drawings:
            characters = dict(
                zip(drawn.states(), ALPHABET, strict=False)
                if len(drawn.states()) <= LETTER_CEILING
                else ()
            )
            by_letter: dict[str, set[str]] = {}
            for row in drawn.cells:
                for state in row:
                    letter = characters.get(shown_state(state))
                    if letter is not None:
                        by_letter.setdefault(letter, set()).add(state.name)

            assert all(len(names) == 1 for names in by_letter.values()), f"{name} {drawn.name}"
            assert set(by_letter) == set(ALPHABET[: len(drawn.states())])


def test_the_letters_hold_at_the_ceiling_itself() -> None:
    states = [
        BlockState(f"m{index:03d}", (("facing", facing),))
        for index in range(CEILING_NAMES)
        for facing in ("north", "south")
    ]

    text = flat(states).as_text()

    assert len(states) == LETTER_CEILING
    assert LEGEND_ORIENTED in text.splitlines()
    assert drawn_rows(text) == [ALPHABET]


def test_past_the_ceiling_the_drawing_collapses_to_one_letter_per_material() -> None:
    names = CEILING_NAMES + 1
    states = [
        BlockState(f"m{index:03d}", (("facing", facing),))
        for index in range(names)
        for facing in ("north", "south")
    ]

    text = flat(states).as_text()

    assert LEGEND_COLLAPSED.format(states=len(states), letters=names) in text.splitlines()
    assert drawn_rows(text) == ["".join(letter * 2 for letter in ALPHABET[:names])]
    assert legend_rows(text) == [
        legend_row(ALPHABET[index], f"minecraft:m{index:03d}", 2) for index in range(names)
    ]


def test_past_the_alphabet_of_materials_the_overflow_still_works_behind_the_collapse() -> None:
    names = LETTER_CEILING + 1
    states = [BlockState(f"m{index:03d}", (("facing", "north"),)) for index in range(names)]

    text = flat(states).as_text()

    assert LEGEND_COLLAPSED.format(states=names, letters=names) in text.splitlines()
    assert drawn_rows(text) == [ALPHABET + OVERFLOW_CHARACTER]
    assert legend_rows(text)[-1] == legend_row(OVERFLOW_CHARACTER, f"minecraft:m{names - 1:03d}", 1)
