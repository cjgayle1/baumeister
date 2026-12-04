"""P4 steps 6, 7 and the step 8 gate build paste and read back as written (ADR-022, T1).

Temporary, for the P4 record. The step 6 and 7 schematics are the sealed sessions' deliverables,
which live outside the repository, so each of those skips when its file is not on this machine.
The gate build's schematic is tracked under the benchmark results and runs on any checkout.
"""

from pathlib import Path
from typing import Final

import pytest

from baumeister.drop import DATA_VERSION
from baumeister.grid import Cell
from baumeister.schematic import read_schematic
from fixtures.paste import GROUND_Y, PasteSession, mismatches

pytestmark = pytest.mark.paste

REPO: Final = Path(__file__).resolve().parents[1]
SEALED: Final = Path.home() / "sealed"
CLAUDE_SCHEM: Final = SEALED / "p4-s06-rerun/build/runs/20260923-180542-stone-cottage/final.schem"
OPENCODE_SCHEM: Final = (
    SEALED / "p4-s07-opencode/build/runs/20260924-134323-mossy-stone-cottage/final.schem"
)
GATE_SCHEM: Final = REPO / "benchmarks/results/2026-09-24-p4-baseline/stone-cottage/run/final.schem"
CLAUDE_CORNER: Final = Cell(2100, GROUND_Y, 1000)
OPENCODE_CORNER: Final = Cell(2160, GROUND_Y, 1000)
GATE_CORNER: Final = Cell(2220, GROUND_Y, 1000)


@pytest.mark.parametrize(
    ("schematic", "corner", "label"),
    [
        (CLAUDE_SCHEM, CLAUDE_CORNER, "p4-s06-claude"),
        (OPENCODE_SCHEM, OPENCODE_CORNER, "p4-s07-opencode"),
        (GATE_SCHEM, GATE_CORNER, "p4-s08-gate-claude"),
    ],
)
def test_the_sealed_build_reads_back_as_written(
    paste_session: PasteSession, schematic: Path, corner: Cell, label: str
) -> None:
    if not schematic.exists():
        pytest.skip(f"{schematic} is not on this machine")
    expected = read_schematic(schematic)

    read = paste_session.paste_schematic(schematic, corner, label)

    assert read.data_version == DATA_VERSION
    assert read.size == expected.size
    assert mismatches(read.blocks, expected.blocks) == []
