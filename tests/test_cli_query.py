"""The three query commands as a person and an agent drive them.

This module covers the wiring and nothing else: exit codes, what lands on stdout against what
lands on stderr, which run is read when none is named, and that a refusal is one line with no
traceback. What the answers say is `tests/test_query_answers.py`'s.
"""

from collections.abc import Callable
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from baumeister.cli import app
from baumeister.run import SCHEMATIC_NAME
from conftest import PLAIN_HELP_ENV, help_text

RunFactory = Callable[[str], Path]

GOLDENS = Path(__file__).resolve().parent / "goldens"

HUT_DOOR = ("4", "1", "2")
HUT_AIR = ("3", "1", "4")
HUT_OUTSIDE = ("3", "1", "10")


def invoke(*arguments: str, env: dict[str, str] | None = None) -> Result:
    return CliRunner().invoke(app, ["query", *arguments], env=env)


def at(root: Path) -> dict[str, str]:
    return {"BAUMEISTER_RUNS_DIR": str(root)}


def refused(result: Result) -> str:
    """The one line a refusal is, with the assertions every refusal shares already made."""
    assert result.exit_code == 1, result.output
    said = result.stderr.strip().splitlines()
    assert len(said) == 1, said
    assert "Traceback" not in result.stderr
    assert "Traceback" not in result.stdout
    assert result.stdout == ""
    return said[0]


def test_plan_prints_the_golden_on_stdout_and_the_provenance_on_stderr(
    run_directory: RunFactory,
) -> None:
    run = run_directory("hut")

    result = invoke("plan", "--run", str(run))

    assert result.exit_code == 0, result.output
    assert result.stdout == GOLDENS.joinpath("hut_plan_y01.txt").read_text(encoding="utf-8")
    assert result.stderr.splitlines() == [
        str(run),
        "level 1 of 1, plan_y01",
        "floor course plan_y00",
    ]


def test_stats_and_block_print_only_their_answer_on_stdout(run_directory: RunFactory) -> None:
    run = run_directory("hut")

    stats = invoke("stats", "--run", str(run))
    block = invoke("block", *HUT_DOOR, "--run", str(run))

    assert stats.exit_code == 0, stats.output
    assert stats.stdout == GOLDENS.joinpath("hut_query_stats.txt").read_text(encoding="utf-8")
    assert stats.stderr.strip() == str(run)
    assert block.exit_code == 0, block.output
    assert block.stdout.startswith("4 1 2  minecraft:oak_door[")
    assert len(block.stdout.strip().splitlines()) == 1
    assert block.stderr.strip() == str(run)


def test_stats_names_the_offset_from_the_blueprint_to_build_space(
    run_directory: RunFactory,
) -> None:
    """The P3 gate author worked this constant out by hand; the gate cottage's origin row."""
    stats = invoke("stats", "--run", str(run_directory("cottage")))

    assert stats.exit_code == 0, stats.output
    assert stats.stdout.splitlines()[1] == "origin      build = blueprint + (3, 1, 3)"


@pytest.mark.parametrize(
    "arguments", [("plan",), ("stats",), ("block", *HUT_DOOR)], ids=["plan", "stats", "block"]
)
def test_with_no_run_the_newest_under_the_environment_root_is_read(
    run_directory: RunFactory, arguments: tuple[str, ...]
) -> None:
    older = run_directory("hut")
    newer = _copied(older, "99991231-235959-hut")

    result = invoke(*arguments, env=at(older.parent))

    assert result.exit_code == 0, result.output
    assert result.stderr.splitlines()[0] == str(newer)


def test_a_raw_course_is_reachable_by_its_view_name(run_directory: RunFactory) -> None:
    run = run_directory("hut")

    result = invoke("plan", "--run", str(run), "--view", "plan_y04")

    assert result.exit_code == 0, result.output
    assert result.stdout == GOLDENS.joinpath("hut_plan_y04.txt").read_text(encoding="utf-8")
    assert "a raw course" in result.stderr


def test_an_empty_runs_root_refuses_and_names_the_directory(tmp_path: Path) -> None:
    root = tmp_path / "runs"
    root.mkdir()

    assert str(root) in refused(invoke("stats", env=at(root)))


def test_a_run_with_no_schematic_refuses_and_names_the_file(run_directory: RunFactory) -> None:
    run = run_directory("hut")
    (run / SCHEMATIC_NAME).unlink()

    assert SCHEMATIC_NAME in refused(invoke("stats", "--run", str(run)))


def test_a_level_that_does_not_exist_refuses_and_names_the_one_that_does(
    run_directory: RunFactory,
) -> None:
    said = refused(invoke("plan", "--run", str(run_directory("hut")), "--level", "2"))

    assert "level 1" in said
    assert "plan_y01" in said


def test_a_build_with_no_storey_refuses_rather_than_drawing_nothing(
    run_directory: RunFactory,
) -> None:
    said = refused(invoke("plan", "--run", str(run_directory("gate_p1"))))

    assert "no storey was detected" in said


def test_a_view_that_is_not_a_plan_refuses(run_directory: RunFactory) -> None:
    said = refused(invoke("plan", "--run", str(run_directory("hut")), "--view", "top"))

    assert "plan_yNN" in said


def test_a_run_that_is_not_there_is_rejected_before_anything_is_read(tmp_path: Path) -> None:
    result = invoke("stats", "--run", str(tmp_path / "nowhere"))

    assert result.exit_code == 2
    assert result.stdout == ""


@pytest.mark.parametrize(
    "arguments",
    [HUT_DOOR, HUT_AIR, HUT_OUTSIDE],
    ids=["placed", "air", "outside"],
)
def test_block_answers_every_cell_with_one_line_and_exit_zero(
    run_directory: RunFactory, arguments: tuple[str, ...]
) -> None:
    result = invoke("block", *arguments, "--run", str(run_directory("hut")))

    assert result.exit_code == 0, result.output
    assert len(result.stdout.strip().splitlines()) == 1


def test_a_negative_coordinate_is_reachable_after_a_double_dash(
    run_directory: RunFactory,
) -> None:
    """`--` ends the options, so the run has to be named before it, which the help says."""
    run = run_directory("hut")

    result = invoke("block", "--run", str(run), "--", "-1", "0", "0")

    assert result.exit_code == 0, result.output
    assert (
        result.stdout.strip()
        == "-1 0 0  outside the build, which spans x 0 to 8, y 0 to 4, z 0 to 9"
    )


def test_the_help_lists_the_three_commands_and_their_options() -> None:
    listed = help_text(invoke("--help", env=PLAIN_HELP_ENV).stdout)
    for command in ("plan", "stats", "block"):
        assert command in listed, listed

    for command, options in (
        ("plan", ("--run", "--level", "--view")),
        ("stats", ("--run",)),
        ("block", ("--run",)),
    ):
        text = help_text(invoke(command, "--help", env=PLAIN_HELP_ENV).stdout)
        for option in options:
            assert option in text, text


def _copied(source: Path, name: str) -> Path:
    """A second run under a name that sorts above every stamp, so "newest" has something to pick."""
    target = source.parent / name
    target.mkdir()
    for item in source.iterdir():
        target.joinpath(item.name).write_bytes(item.read_bytes())
    return target
