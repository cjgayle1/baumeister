"""The P2 twins, linted: the done-condition of this step, in counts and shapes only.

`tests/test_gate_p2.py`'s discipline is binding here. Nothing in this file names a cell of either
twin, because a test that went looking for a planted defect would replace the thing the P2 gate
measures. What is asserted is how many of each thing each check finds and that the difference
between the twins is exactly the four planted defects that correspond to a check.

Two of the five planted defects correspond to no check among the nine (A4). A flipped stair facing
and a fence rail one cell short are neither floating, a gap, a sealed or unlit room, an off-palette
block, a roof hole nor a flat wall: they were designed for a human's visual hunt at P2 step 9.
Reporting nothing for them is the correct behaviour, and the test that compares the twins check
by check asserts it from the other side.

The clean twin is not lint clean, and that is the point of A3. It is written entirely in the P1 raw
verbs and it has long blank elevations, so its flat-wall count and its raw share are both true
positives and both are exactly what P3's primitives and techniques exist to fix. What "the clean
twin reports none" means here is: none of the five planted defects, under any check.
"""

from collections.abc import Callable

import pytest

from baumeister.grid import Grid
from baumeister.lint import CheckName, lint_build

GridFactory = Callable[[str], Grid]

CLEAN = "gate_p2"
DEFECTS = "gate_p2_defects"

STRUCTURAL = (
    CheckName.FLOATING_BLOCKS,
    CheckName.FLOOR_GAPS,
    CheckName.UNSUPPORTED_DOORS,
    CheckName.UNREACHABLE_LEVELS,
    CheckName.UNLIT_ROOMS,
    CheckName.SEALED_ROOMS,
    CheckName.OFF_PALETTE_BLOCKS,
    CheckName.ROOF_COVERAGE,
)
"""The eight the clean twin must report nothing for. Flat walls is the ninth and is left out on
purpose: the P2 house genuinely has blank elevations, which is a true positive (A3)."""

PLANTED = {
    CheckName.FLOATING_BLOCKS: 1,
    CheckName.FLOOR_GAPS: 1,
    CheckName.UNLIT_ROOMS: 1,
    CheckName.SEALED_ROOMS: 1,
}
"""The four planted defects that correspond to a check, and how much each one is."""


@pytest.mark.parametrize("name", [str(check) for check in STRUCTURAL])
def test_the_clean_twin_reports_nothing_structural(name: str, fixture_grid: GridFactory) -> None:
    assert lint_build(fixture_grid(CLEAN)).check(CheckName(name)).clean


def test_the_defect_twin_reports_each_planted_defect_under_its_own_check(
    fixture_grid: GridFactory,
) -> None:
    report = lint_build(fixture_grid(DEFECTS))

    assert {name: report.check(name).count for name in PLANTED} == PLANTED


def test_the_defect_twin_reports_nothing_under_the_other_four_structural_checks(
    fixture_grid: GridFactory,
) -> None:
    report = lint_build(fixture_grid(DEFECTS))

    others = [name for name in STRUCTURAL if name not in PLANTED]

    assert [name for name in others if not report.check(name).clean] == []


def test_the_floating_block_is_one_island_and_the_floor_gap_is_one_group(
    fixture_grid: GridFactory,
) -> None:
    """A count says how much; the number of locations says how many separate things it is."""
    report = lint_build(fixture_grid(DEFECTS))

    assert len(report.check(CheckName.FLOATING_BLOCKS).first) == 1
    assert len(report.check(CheckName.FLOOR_GAPS).first) == 1


def test_the_two_twins_report_the_same_flat_wall_count(fixture_grid: GridFactory) -> None:
    """The P2 house's blank elevations are the house's, not a defect's: the planted five move
    nothing here."""
    clean = lint_build(fixture_grid(CLEAN)).check(CheckName.FLAT_WALLS)
    defects = lint_build(fixture_grid(DEFECTS)).check(CheckName.FLAT_WALLS)

    assert clean.count == defects.count
    assert clean.count > 0


def test_the_twins_differ_by_exactly_four_checks(fixture_grid: GridFactory) -> None:
    """Four and not five: the flipped stair facing and the short fence rail are a hunter's
    defects and correspond to no structural judgement (A4)."""
    clean = lint_build(fixture_grid(CLEAN))
    defects = lint_build(fixture_grid(DEFECTS))

    moved = [name for name in CheckName if clean.check(name).count != defects.check(name).count]

    assert moved == sorted(PLANTED, key=list(CheckName).index)


def test_the_clean_twin_is_one_mass_and_the_defect_twin_is_two(fixture_grid: GridFactory) -> None:
    clean = lint_build(fixture_grid(CLEAN)).check(CheckName.FLOATING_BLOCKS)

    assert clean.count == 0
    assert lint_build(fixture_grid(DEFECTS)).check(CheckName.FLOATING_BLOCKS).count == 1


def test_every_location_either_twin_reports_is_inside_its_own_frame(
    fixture_grid: GridFactory,
) -> None:
    for name in (CLEAN, DEFECTS):
        grid = fixture_grid(name)
        frame = grid.bounds()
        assert frame is not None
        width, height, length = frame.size
        for check in lint_build(grid, locations=0).checks:
            for finding in check.first:
                assert 0 <= finding.cell.x < width
                assert 0 <= finding.cell.y < height
                assert 0 <= finding.cell.z < length
