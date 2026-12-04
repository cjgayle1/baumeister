"""The P1 gate (step 11): the CLI's run of fixtures/gate_p1.py through both lanes (ADR-022).

T1 pastes the run's own final.schem and reads it back as written. T2 places the run's recorded
writes through `/setblock`, doors as the finalizer completed them (DV1), and the game must connect
everything as the finalizer did. The expectation in both lanes is the CLI's final.schem.
"""

import subprocess
import sysconfig
from pathlib import Path
from typing import Final

import pytest

from baumeister.drop import DATA_VERSION
from baumeister.events import read_events
from baumeister.finalize import finalize
from baumeister.grid import Cell, Grid
from baumeister.registry import default_registry
from baumeister.run import RunDirectory
from baumeister.schematic import read_schematic
from fixtures.paste import GROUND_Y, PasteSession, mismatches, with_finalized_doors

pytestmark = pytest.mark.paste

CLI: Final = Path(sysconfig.get_path("scripts")) / "baumeister"
GATE: Final = Path(__file__).resolve().parent.parent / "fixtures" / "gate_p1.py"
T1_CORNER: Final = Cell(1896, GROUND_Y, 1000)
T2_CORNER: Final = Cell(1960, GROUND_Y, 1000)
BUILD_TIMEOUT: Final = 120


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> RunDirectory:
    runs = tmp_path_factory.mktemp("gate") / "runs"
    result = subprocess.run(
        [str(CLI), "build", str(GATE), "--runs", str(runs), "--seed", "7"],
        capture_output=True,
        text=True,
        check=False,
        timeout=BUILD_TIMEOUT,
    )
    assert result.returncode == 0, result.stderr
    lines = result.stdout.strip().splitlines()
    assert lines, result.stdout
    directory = Path(lines[0])
    assert all(line.startswith(str(directory)) for line in lines[1:]), result.stdout
    return RunDirectory(path=directory)


def test_t1_the_gate_schematic_reads_back_as_the_cli_wrote_it(
    paste_session: PasteSession, run: RunDirectory
) -> None:
    expected = read_schematic(run.schematic_path)

    read = paste_session.paste_schematic(run.schematic_path, T1_CORNER, "gate-p1")

    assert read.data_version == DATA_VERSION
    assert read.size == expected.size
    assert mismatches(read.blocks, expected.blocks) == []


def test_t2_the_game_connects_the_gate_as_the_finalizer_did(
    paste_session: PasteSession, run: RunDirectory
) -> None:
    replayed = Grid()
    for event in read_events(run.events_path):
        replayed.set_block(event.x, event.y, event.z, event.state, event.label)
    placed = with_finalized_doors(replayed, finalize(replayed), default_registry())

    read = paste_session.place(placed, T2_CORNER, "gate-p1-placed")

    assert read.data_version == DATA_VERSION
    assert mismatches(read.blocks, read_schematic(run.schematic_path).blocks) == []
