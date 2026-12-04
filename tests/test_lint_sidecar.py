"""`lint.json`, as a value on disk.

Modelled on `tests/test_render_sidecar.py`: plain values, no Node, no subprocess, no run
directory. What matters about this file is the same thing that matters about `views.json`, that
the agent loop can diff one iteration's against the next's, so the assertions are about the shape
being the same at every run rather than about what any one build reported.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from baumeister.grid import Cell, Grid
from baumeister.lint import (
    LINT_NAME,
    LINT_SCHEMA,
    CheckName,
    lint_build,
    write_lint_json,
)

GridFactory = Callable[[str], Grid]

CLEAN = "gate_p2"
DEFECTS = "gate_p2_defects"
HUT = "hut"


def written(grid: Grid, directory: Path, *, events: bool = True) -> dict[str, Any]:
    report = lint_build(grid, events=grid.events if events else None)
    path = write_lint_json(report, directory)
    assert path == directory / LINT_NAME
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def test_the_file_carries_its_schema_and_every_one_of_the_nine_keys(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    payload = written(fixture_grid(HUT), tmp_path)

    assert payload["schema"] == LINT_SCHEMA
    assert list(payload["checks"]) == [str(name) for name in CheckName]


def test_a_check_at_zero_is_written_out_like_any_other(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    """A file whose keys change between builds is a file two iterations cannot be diffed from."""
    payload = written(fixture_grid(CLEAN), tmp_path)

    for name in CheckName:
        row = payload["checks"][str(name)]
        assert set(row) == {"count", "unit", "first"}
        assert isinstance(row["count"], int)
        assert row["unit"]


def test_the_counts_round_trip_what_the_report_said(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    grid = fixture_grid(CLEAN)
    report = lint_build(grid, events=grid.events)
    payload = written(grid, tmp_path)

    assert payload["clean"] == report.clean
    assert payload["findings"] == report.findings
    assert {name: payload["checks"][name]["count"] for name in payload["checks"]} == {
        str(check.name): check.count for check in report.checks
    }


def test_the_raw_block_carries_the_share_the_ceiling_and_the_histogram(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    payload = written(fixture_grid(CLEAN), tmp_path)

    raw = payload["raw"]
    assert raw["cells"] == raw["raw"] == 1186
    assert raw["stray"] == 0
    assert raw["share"] == 1.0
    assert raw["ceiling"] == 0.05
    assert raw["over"] is True
    assert raw["by_block"][0]["count"] >= raw["by_block"][-1]["count"]


def test_the_carve_block_follows_the_raw_block_and_reads_on_the_same_base(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    grid = fixture_grid(CLEAN)
    payload = written(grid, tmp_path)

    assert list(payload)[-2:] == ["raw", "carve"]
    carve = payload["carve"]
    assert set(carve) == {"cells", "carved", "cut", "share", "by_verb", "first"}
    assert carve["cells"] == payload["raw"]["cells"]
    assert carve["share"] == (carve["carved"] / carve["cells"] if carve["cells"] else 0.0)
    for row in carve["by_verb"]:
        assert set(row) == {"name", "count"}


def test_a_run_with_no_events_writes_a_null_raw_block(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    payload = written(fixture_grid(HUT), tmp_path, events=False)

    assert payload["raw"] is None
    assert payload["carve"] is None
    assert list(payload["checks"]) == [str(name) for name in CheckName]


def test_no_check_writes_more_than_ten_locations(tmp_path: Path, fixture_grid: GridFactory) -> None:
    """The full list is what `baumeister lint --limit 0` prints; a sidecar stays a sidecar."""
    grid = fixture_grid(CLEAN)
    report = lint_build(grid, events=grid.events, locations=0)
    path = write_lint_json(report, tmp_path)
    payload = cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))

    for row in payload["checks"].values():
        assert len(row["first"]) <= 10
    assert len(payload["raw"]["first"]) <= 10


def test_a_location_is_three_build_space_numbers_the_blueprint_cell_and_a_phrase(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    payload = written(fixture_grid(CLEAN), tmp_path)

    for row in payload["checks"].values():
        for location in row["first"]:
            assert set(location) == {"x", "y", "z", "blueprint", "detail"}
            assert set(location["blueprint"]) == {"x", "y", "z"}
            assert min(location["x"], location["y"], location["z"]) >= 0


def test_on_build_the_blueprint_cell_is_build_space_plus_the_grid_corner(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    """`build` lints the finalized grid still in the blueprint's frame, so its own minimum
    corner is the origin. The defect twin's is not zero, and the raw share is held too."""
    grid = fixture_grid(DEFECTS)
    bounds = grid.bounds()
    assert bounds is not None and bounds.min != Cell(0, 0, 0)
    payload = written(grid, tmp_path)

    located = [location for row in payload["checks"].values() for location in row["first"]]
    located += payload["raw"]["first"]
    assert located
    for location in located:
        assert _blueprint(location) == _build(location, bounds.min)


def test_an_origin_handed_in_wins_over_the_grid_corner(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    """What `lint --run` relies on: the grid out of a schematic sits at zero, and the origin is
    the schematic's Offset."""
    grid = fixture_grid(DEFECTS)
    origin = Cell(5, 0, 0)
    report = lint_build(grid, events=grid.events, origin=origin)
    payload = cast(
        dict[str, Any], json.loads(write_lint_json(report, tmp_path).read_text(encoding="utf-8"))
    )

    located = [location for row in payload["checks"].values() for location in row["first"]]
    assert located
    for location in located:
        assert _blueprint(location) == _build(location, origin)


def test_the_same_report_writes_the_same_bytes_twice(
    tmp_path: Path, fixture_grid: GridFactory
) -> None:
    grid = fixture_grid(CLEAN)
    report = lint_build(grid, events=grid.events)
    first = (tmp_path / "first").resolve()
    second = (tmp_path / "second").resolve()

    assert (
        write_lint_json(report, first).read_bytes() == write_lint_json(report, second).read_bytes()
    )


def test_the_writer_makes_the_directory_it_writes_into(tmp_path: Path) -> None:
    path = write_lint_json(lint_build(Grid()), tmp_path / "iter_01")

    assert path.is_file()


def _blueprint(location: dict[str, Any]) -> Cell:
    corner = location["blueprint"]
    return Cell(corner["x"], corner["y"], corner["z"])


def _build(location: dict[str, Any], origin: Cell) -> Cell:
    return Cell(location["x"] + origin.x, location["y"] + origin.y, location["z"] + origin.z)
