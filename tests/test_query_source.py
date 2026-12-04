"""Finding a run on disk and reading the build back out of it.

Two properties carry this module. The newest run is the greatest name, not the freshest mtime, so
a runs tree that has been copied still reads in creation order. And the grid that comes back out
of `final.schem` draws the same plan as the grid that went in, which is what makes the schematic
the finalized truth D16 says it is rather than an approximation of it.
"""

from collections.abc import Callable
from pathlib import Path

import pytest

from baumeister.grid import Cell, Grid
from baumeister.query import RunUnreadable, read_run
from baumeister.run import MANIFEST_NAME, SCHEMATIC_NAME
from baumeister.views import plan

GridFactory = Callable[[str], Grid]
RunFactory = Callable[[str], Path]

HUT_BLOCKS = 222
HUT_PLAN_Y = 1
COTTAGE_ORIGIN = Cell(-3, -1, -3)


def test_the_grid_read_back_sits_at_the_origin(
    run_directory: RunFactory, fixture_grid: GridFactory
) -> None:
    source = read_run(run_directory("hut"))

    bounds = source.grid.bounds()
    assert bounds is not None
    assert bounds.min == (0, 0, 0)
    assert len(source.grid) == HUT_BLOCKS == len(fixture_grid("hut"))


def test_the_origin_is_the_blueprint_coordinate_of_the_build_space_corner(
    run_directory: RunFactory, fixture_grid: GridFactory
) -> None:
    """Read out of the schematic's Offset, which is the blueprint's own minimum corner."""
    bounds = fixture_grid("cottage").bounds()

    assert bounds is not None
    assert read_run(run_directory("cottage")).origin == COTTAGE_ORIGIN == bounds.min


def test_the_plan_survives_the_round_trip(
    run_directory: RunFactory, fixture_grid: GridFactory
) -> None:
    """The step's done-condition at the source seam: reading a run back loses nothing.

    A projection's columns and rows are build-space indices, so the drawing is translation
    invariant and the two texts are equal byte for byte rather than equal up to an offset.
    """
    source = read_run(run_directory("hut"))

    assert (
        plan(source.grid, HUT_PLAN_Y).as_text() == plan(fixture_grid("hut"), HUT_PLAN_Y).as_text()
    )


def test_with_no_argument_the_newest_run_under_the_environment_root_is_read(
    run_directory: RunFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = run_directory("hut")
    second = _named(first.parent, "99991231-235959-hut", first)
    monkeypatch.setenv("BAUMEISTER_RUNS_DIR", str(first.parent))

    assert read_run().path == second


def test_a_run_with_no_schematic_names_the_missing_file(run_directory: RunFactory) -> None:
    run = run_directory("hut")
    (run / SCHEMATIC_NAME).unlink()

    with pytest.raises(RunUnreadable) as refused:
        read_run(run)

    assert SCHEMATIC_NAME in str(refused.value)
    assert str(run) in str(refused.value)


def test_an_empty_root_says_which_directory_it_looked_in(tmp_path: Path) -> None:
    root = tmp_path / "runs"
    root.mkdir()

    with pytest.raises(RunUnreadable) as refused:
        read_run(root=root)

    assert str(root) in str(refused.value)


def test_a_root_that_is_not_there_is_refused_the_same_way(tmp_path: Path) -> None:
    root = tmp_path / "nowhere"

    with pytest.raises(RunUnreadable) as refused:
        read_run(root=root)

    assert str(root) in str(refused.value)


def test_a_run_path_that_is_not_a_directory_is_refused(tmp_path: Path) -> None:
    with pytest.raises(RunUnreadable) as refused:
        read_run(tmp_path / "nowhere")

    assert "nowhere" in str(refused.value)


def test_a_directory_with_no_manifest_is_passed_over(run_directory: RunFactory) -> None:
    run = run_directory("hut")
    stray = run.parent / "99991231-235959-hut.bak"
    stray.mkdir()
    (stray / SCHEMATIC_NAME).write_bytes(b"not a schematic")

    assert read_run(root=run.parent).path == run
    assert not (stray / MANIFEST_NAME).exists()


def _named(root: Path, name: str, source: Path) -> Path:
    """A copy of a written run under a name that sorts above every stamp."""
    target = root / name
    target.mkdir()
    for item in source.iterdir():
        target.joinpath(item.name).write_bytes(item.read_bytes())
    return target
