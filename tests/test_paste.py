"""The paste lane: T1 and T2 against a real 26.2 server with WorldEdit (ADR-022).

Every case owns a corner far from every other, so a leftover from one case or an earlier session
never sits beside another. The comparison is in the relative frame, as in the round trip.
"""

from collections.abc import Callable
from typing import Final

import pytest

from baumeister.drop import DATA_VERSION
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.schematic import Size, relative_cells
from fixtures.paste import GROUND_Y, PasteSession, mismatches
from fixtures.structures import (
    doors,
    fence_pair,
    fence_pair_claiming_a_side,
    fences,
    hollow_box,
    panes,
    solid_cube,
    stairs,
    walls,
)

pytestmark = pytest.mark.paste

T1_CASES: Final[dict[str, Callable[[], Grid]]] = {
    "a solid cube": solid_cube,
    "a hollow box": hollow_box,
    "finalized fences": lambda: finalize(fences()),
    "finalized walls": lambda: finalize(walls()),
    "finalized panes": lambda: finalize(panes()),
    "finalized stairs": lambda: finalize(stairs()),
    "finalized doors": lambda: finalize(doors()),
}
T2_CASES: Final[dict[str, Callable[[], Grid]]] = {
    "a fence pair": fence_pair,
    "a fence pair claiming a side": fence_pair_claiming_a_side,
    "fences": fences,
    "walls": walls,
    "panes": panes,
    "stairs": stairs,
}
T2_FINALIZED_CASES: Final[dict[str, Callable[[], Grid]]] = {
    "doors": doors,
}

CORNERS: Final = {
    "a solid cube": Cell(1000, GROUND_Y, 1000),
    "a hollow box": Cell(1064, GROUND_Y, 1000),
    "a fence pair": Cell(1128, GROUND_Y, 1000),
    "a fence pair claiming a side": Cell(1192, GROUND_Y, 1000),
    "finalized fences": Cell(1256, GROUND_Y, 1000),
    "fences": Cell(1320, GROUND_Y, 1000),
    "finalized walls": Cell(1384, GROUND_Y, 1000),
    "walls": Cell(1448, GROUND_Y, 1000),
    "finalized panes": Cell(1512, GROUND_Y, 1000),
    "panes": Cell(1576, GROUND_Y, 1000),
    "finalized stairs": Cell(1640, GROUND_Y, 1000),
    "stairs": Cell(1704, GROUND_Y, 1000),
    "finalized doors": Cell(1768, GROUND_Y, 1000),
    "doors": Cell(1832, GROUND_Y, 1000),
}


def slug(case: str) -> str:
    return case.replace(" ", "-")


@pytest.mark.parametrize("case", list(T1_CASES))
def test_t1_a_pasted_structure_reads_back_as_written(
    paste_session: PasteSession, case: str
) -> None:
    grid = T1_CASES[case]()
    bounds = grid.bounds()
    assert bounds is not None

    read = paste_session.paste(grid, CORNERS[case], slug(case))

    assert read.data_version == DATA_VERSION
    assert read.size == Size(*bounds.size)
    assert read.blocks == relative_cells(grid)


@pytest.mark.parametrize("case", list(T2_CASES))
def test_t2_the_game_connects_a_placed_structure_as_the_finalizer_does(
    paste_session: PasteSession, case: str
) -> None:
    grid = T2_CASES[case]()

    read = paste_session.place(grid, CORNERS[case], slug(case))

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalize(grid))) == []


@pytest.mark.parametrize("case", list(T2_FINALIZED_CASES))
def test_t2_the_game_completes_a_placed_finalized_structure_as_the_finalizer_does(
    paste_session: PasteSession, case: str
) -> None:
    """For states the game computes only for a player (door hinge, DV1): place the finalizer's
    output, with the fixture sending only what the game cannot compute, and read back equal."""
    finalized = finalize(T2_FINALIZED_CASES[case]())

    read = paste_session.place(finalized, CORNERS[case], slug(case))

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, relative_cells(finalized)) == []
