"""`baumeister lint` as a person and an agent drive it.

This module covers the wiring and nothing else: the exit code, what lands on stdout against what
lands on stderr, which run is read when none is named, and what happens to a run whose events file
is not there. What the checks say is `tests/test_lint_checks.py`'s and what the twins report is
`tests/test_lint_twins.py`'s.

The one rule this file exists to hold is D9's: a finding never changes the exit code. Every test
here that lints something with findings asserts zero, because the day lint starts failing builds
is the day the agent stops running it.
"""

from collections.abc import Callable
from pathlib import Path

from typer.testing import CliRunner, Result

from baumeister.cli import app
from baumeister.lint import CheckName
from baumeister.run import EVENTS_NAME
from conftest import PLAIN_HELP_ENV, help_text

RunFactory = Callable[[str], Path]

CLEAN = "gate_p2"
HUT = "hut"
DEFECTS = "gate_p2_defects"
DEFECTS_ORIGIN = (-1, 0, -1)
BLUEPRINT = "blueprint ("
BUILD = "  build ("


def invoke(*arguments: str, env: dict[str, str] | None = None) -> Result:
    return CliRunner().invoke(app, ["lint", *arguments], env=env)


def at(root: Path) -> dict[str, str]:
    return {"BAUMEISTER_RUNS_DIR": str(root)}


def test_a_finished_run_lints_and_exits_zero(run_directory: RunFactory) -> None:
    run = run_directory(CLEAN)

    result = invoke("--run", str(run))

    assert result.exit_code == 0, result.output
    assert result.stderr.splitlines() == [str(run)]
    assert result.stdout.startswith("lint: ")


def test_every_one_of_the_nine_is_named_whatever_it_found(run_directory: RunFactory) -> None:
    result = invoke("--run", str(run_directory(HUT)))

    for name in CheckName:
        assert str(name) in result.stdout


def test_a_check_that_found_nothing_says_clean_rather_than_zero(
    run_directory: RunFactory,
) -> None:
    result = invoke("--run", str(run_directory(HUT)))

    assert f"{CheckName.FLOATING_BLOCKS}".ljust(20) + "clean" in result.stdout


def test_a_run_with_findings_still_exits_zero(run_directory: RunFactory) -> None:
    """D9, stated as a test: a failed build is a broken blueprint, not a bad one."""
    result = invoke("--run", str(run_directory("gate_p2_defects")))

    assert result.exit_code == 0, result.output
    assert str(CheckName.FLOATING_BLOCKS) in result.stdout


def test_the_raw_share_is_read_out_of_the_events_file(run_directory: RunFactory) -> None:
    """`final.schem` carries no labels at all, so a run read back without its events would look
    entirely raw whatever wrote it."""
    result = invoke("--run", str(run_directory(HUT)))

    assert "raw: 0 of 222 cells (0.0%), under the 5% ceiling" in result.stdout


def test_the_carve_block_is_read_from_the_events_file_and_the_raw_block_stays_last(
    run_directory: RunFactory,
) -> None:
    result = invoke("--run", str(run_directory(HUT)))

    assert "carve: 0 of 222 cells (0.0%) emptied after they were filled" in result.stdout
    assert result.stdout.rstrip().splitlines()[-1].startswith("raw:")


def test_a_run_whose_events_file_is_gone_still_lints(run_directory: RunFactory) -> None:
    run = run_directory(CLEAN)
    (run / EVENTS_NAME).unlink()

    result = invoke("--run", str(run))

    assert result.exit_code == 0, result.output
    assert EVENTS_NAME in result.stderr
    assert "raw: not measured" in result.stdout
    assert "carve: not measured" in result.stdout
    for name in CheckName:
        assert str(name) in result.stdout


def test_with_no_run_named_the_newest_one_under_the_runs_root_is_read(
    run_directory: RunFactory,
) -> None:
    run = run_directory(HUT)

    result = invoke(env=at(run.parent))

    assert result.exit_code == 0, result.output
    assert result.stderr.splitlines()[0] == str(run)


def test_a_path_that_is_not_a_run_refuses_in_one_line(tmp_path: Path) -> None:
    result = invoke("--run", str(tmp_path))

    assert result.exit_code == 1
    assert result.stdout == ""
    assert len(result.stderr.strip().splitlines()) == 1
    assert "Traceback" not in result.stderr


def test_with_no_run_anywhere_the_reader_says_so(tmp_path: Path) -> None:
    result = invoke(env=at(tmp_path))

    assert result.exit_code == 1
    assert "no run" in result.stderr


def test_the_limit_prints_more_locations_than_the_default(run_directory: RunFactory) -> None:
    run = run_directory(CLEAN)

    default = invoke("--run", str(run))
    every = invoke("--run", str(run), "--limit", "0")

    assert len(every.stdout.splitlines()) > len(default.stdout.splitlines())
    assert every.exit_code == 0, every.output


def test_a_limit_of_one_prints_one_location_per_check(run_directory: RunFactory) -> None:
    run = run_directory(CLEAN)

    one = invoke("--run", str(run), "--limit", "1")
    default = invoke("--run", str(run))

    assert len(one.stdout.splitlines()) < len(default.stdout.splitlines())


def test_the_locations_it_prints_are_the_ones_query_block_answers_about(
    run_directory: RunFactory,
) -> None:
    run = run_directory("gate_p2_defects")

    printed = invoke("--run", str(run)).stdout
    where = next(line for line in printed.splitlines() if "(" in line).rpartition("(")[2]
    x, y, z = (part.strip() for part in where.partition(")")[0].split(","))

    answered = CliRunner().invoke(app, ["query", "block", "--run", str(run), "--", x, y, z])

    assert answered.exit_code == 0, answered.output
    assert "outside the build" not in answered.stdout


def test_a_location_is_printed_in_the_blueprint_frame_and_then_in_build_space(
    run_directory: RunFactory,
) -> None:
    """The twin's origin is not zero on two axes, so a `--run` that dropped the schematic's
    Offset would print two equal frames here."""
    printed = invoke("--run", str(run_directory(DEFECTS))).stdout

    line = next(line for line in printed.splitlines() if str(CheckName.FLOATING_BLOCKS) in line)
    assert "blueprint (11, 13, 0)  build (12, 13, 1)" in line


def test_every_location_carries_both_frames_a_constant_apart(run_directory: RunFactory) -> None:
    printed = invoke("--run", str(run_directory(DEFECTS)), "--limit", "0").stdout

    located = [
        line
        for line in printed.splitlines()
        if "(" in line and "raw:" not in line and "carve:" not in line
    ]
    assert located
    for line in located:
        assert BLUEPRINT in line and BUILD in line, line
        blueprint = _cell(line.partition(BLUEPRINT)[2])
        build = _cell(line.partition(BUILD)[2])
        assert tuple(b - a for a, b in zip(build, blueprint, strict=True)) == DEFECTS_ORIGIN


def test_the_command_is_listed_in_the_help() -> None:
    text = help_text(CliRunner().invoke(app, ["--help"], env=PLAIN_HELP_ENV).stdout)

    assert "lint" in text


def test_its_own_help_names_the_options() -> None:
    text = help_text(invoke("--help", env=PLAIN_HELP_ENV).stdout)

    for option in ("--run", "--limit"):
        assert option in text, text


def _cell(after: str) -> tuple[int, ...]:
    return tuple(int(part) for part in after.partition(")")[0].split(","))
