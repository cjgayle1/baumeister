import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest

from baumeister import __version__
from baumeister.block import BlockState
from baumeister.build import Build
from baumeister.drop import DATA_VERSION, DROP
from baumeister.events import read_events
from baumeister.grid import Grid
from baumeister.run import (
    BLUEPRINT_NAME,
    EVENTS_NAME,
    FIRST_ITERATION,
    MANIFEST_NAME,
    MANIFEST_SCHEMA,
    PROMPT_NAME,
    RENDERS_NAME,
    Iteration,
    Manifest,
    ManifestInvalid,
    NoIteration,
    NoRun,
    RunDirectory,
    default_runs_root,
    detect_harness,
    iteration_name,
    latest_iteration,
    latest_run,
    new_manifest,
    read_manifest,
    run_slug,
    write_iteration,
    write_run,
)

PROMPT = "a small stone hut with a shingled roof"
STAMPED = "2026-09-16T17:04:11-07:00"
HARNESS_VARIABLES = ("BAUMEISTER_HARNESS", "CLAUDECODE", "OPENCODE_PID")


@pytest.fixture
def no_harness(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in HARNESS_VARIABLES:
        monkeypatch.delenv(name, raising=False)


def a_manifest(**changed: object) -> Manifest:
    manifest = new_manifest(prompt=PROMPT, seed=1337, api_version=0)
    return replace(manifest, **changed)


def a_build(state: str = "stone", label: str = "floor") -> Build:
    grid = Grid()
    grid.fill(0, 0, 0, 1, 0, 1, BlockState(state), label=label)
    return Build.of(grid)


def test_a_run_leaves_three_files(tmp_path: Path, no_harness: None) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())

    assert run.manifest_path == run.path / MANIFEST_NAME
    assert run.prompt_path == run.path / PROMPT_NAME
    assert run.events_path == run.path / EVENTS_NAME
    assert sorted(path.name for path in run.path.iterdir()) == sorted(
        (MANIFEST_NAME, PROMPT_NAME, EVENTS_NAME)
    )


def test_the_prompt_file_holds_the_prompt_verbatim(tmp_path: Path, no_harness: None) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())

    assert run.prompt_path.read_text(encoding="utf-8") == PROMPT


def test_the_events_file_reads_back_equal_to_the_build(tmp_path: Path, no_harness: None) -> None:
    build = a_build()

    run = write_run(tmp_path, "hut", a_manifest(), build)

    assert read_events(run.events_path) == build.events


@pytest.mark.parametrize("iterations", [(), (Iteration(index=1, directory="iter_01"),)])
def test_a_manifest_reads_back_equal_to_the_one_written(
    tmp_path: Path, no_harness: None, iterations: tuple[Iteration, ...]
) -> None:
    manifest = a_manifest(iterations=iterations, style="cottage", parent="20260916-120000-hut")

    run = write_run(tmp_path, "hut", manifest, a_build())

    assert read_manifest(run.manifest_path) == manifest


def test_the_same_manifest_and_build_write_the_same_directory(
    tmp_path: Path, no_harness: None
) -> None:
    manifest, build = a_manifest(), a_build()
    one, two = tmp_path / "one", tmp_path / "two"

    first = write_run(one, "hut", manifest, build)
    second = write_run(two, "hut", manifest, build)

    assert first.path.name == second.path.name
    assert first.manifest_path.read_bytes() == second.manifest_path.read_bytes()
    assert first.events_path.read_bytes() == second.events_path.read_bytes()
    assert first.prompt_path.read_bytes() == second.prompt_path.read_bytes()


def test_the_directory_name_comes_from_created_at_and_not_from_a_second_clock(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(created_at=STAMPED), a_build())

    assert run.path.name == "20260916-170411-hut"


def test_a_slug_is_made_safe_on_the_way_into_a_directory_name(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "../A Small Hut!", a_manifest(created_at=STAMPED), a_build())

    assert run.path.name == "20260916-170411-a-small-hut"
    assert run.path.parent == tmp_path


def test_a_taken_name_gains_a_number(tmp_path: Path, no_harness: None) -> None:
    manifest = a_manifest(created_at=STAMPED)

    first = write_run(tmp_path, "hut", manifest, a_build("stone"))
    second = write_run(tmp_path, "hut", manifest, a_build("oak_planks"))
    third = write_run(tmp_path, "hut", manifest, a_build("cobblestone"))

    assert first.path.name == "20260916-170411-hut"
    assert second.path.name == "20260916-170411-hut-2"
    assert third.path.name == "20260916-170411-hut-3"
    assert "stone" in first.events_path.read_text(encoding="utf-8")
    assert "oak_planks" in second.events_path.read_text(encoding="utf-8")
    assert "oak_planks" not in first.events_path.read_text(encoding="utf-8")


def test_the_manifest_file_is_readable_by_a_person(tmp_path: Path, no_harness: None) -> None:
    run = write_run(tmp_path, "hut", a_manifest(created_at=STAMPED), a_build())

    raw = run.manifest_path.read_text(encoding="utf-8")
    assert raw.endswith("\n")
    assert "\n  " in raw
    assert list(json.loads(raw)) == [
        "schema",
        "baumeister_version",
        "created_at",
        "prompt",
        "style",
        "seed",
        "api_version",
        "drop",
        "data_version",
        "harness",
        "parent",
        "iterations",
    ]


def test_new_manifest_fills_the_fields_the_step_owns(no_harness: None) -> None:
    manifest = new_manifest(prompt=PROMPT, seed=1337, api_version=0)

    assert manifest.schema == MANIFEST_SCHEMA == 1
    assert manifest.drop == DROP
    assert manifest.data_version == DATA_VERSION
    assert manifest.baumeister_version == __version__
    assert manifest.harness == detect_harness()
    assert manifest.style is None
    assert manifest.parent is None
    assert manifest.iterations == ()


def test_created_at_is_an_offset_aware_timestamp(no_harness: None) -> None:
    created = datetime.fromisoformat(new_manifest(prompt=PROMPT, seed=1, api_version=0).created_at)

    assert created.tzinfo is not None
    assert created.utcoffset() is not None


def test_the_drop_is_never_an_argument(no_harness: None) -> None:
    with pytest.raises(TypeError):
        new_manifest(prompt=PROMPT, seed=1, api_version=0, drop="1.20")  # type: ignore[call-arg]


def test_a_manifest_is_frozen(no_harness: None) -> None:
    manifest = new_manifest(prompt=PROMPT, seed=1, api_version=0)

    with pytest.raises(Exception):  # noqa: B017
        manifest.seed = 2  # type: ignore[misc]


def test_an_override_names_the_harness(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BAUMEISTER_HARNESS", "ci")
    monkeypatch.setenv("CLAUDECODE", "1")

    assert detect_harness() == "ci"


@pytest.mark.parametrize("override", ["", "   "])
def test_an_empty_override_falls_through_to_detection(
    monkeypatch: pytest.MonkeyPatch, override: str
) -> None:
    monkeypatch.setenv("BAUMEISTER_HARNESS", override)
    monkeypatch.delenv("CLAUDECODE", raising=False)
    monkeypatch.delenv("OPENCODE_PID", raising=False)

    assert detect_harness() == "unknown"


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        ({"CLAUDECODE": "1"}, "claude-code"),
        ({"OPENCODE_PID": "999"}, "opencode"),
        ({"CLAUDECODE": "1", "OPENCODE_PID": "999"}, "claude-code"),
        ({}, "unknown"),
    ],
)
def test_detection_is_ordered_so_a_leaked_variable_cannot_win(
    monkeypatch: pytest.MonkeyPatch, environment: dict[str, str], expected: str
) -> None:
    for name in HARNESS_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    for name, value in environment.items():
        monkeypatch.setenv(name, value)

    assert detect_harness() == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("hut", "hut"),
        ("A Small Stone Hut", "a-small-stone-hut"),
        ("a  small -- hut", "a-small-hut"),
        ("  hut!  ", "hut"),
        ("../../etc/passwd", "etc-passwd"),
        ("hut/roof", "hut-roof"),
        ("", "build"),
        ("!!!", "build"),
        ("..", "build"),
        ("a" * 80, "a" * 48),
        (f"{'b' * 48}-tower", "b" * 48),
    ],
)
def test_a_slug_is_lowercase_hyphenated_and_capped(text: str, expected: str) -> None:
    assert run_slug(text) == expected


def test_the_runs_root_honours_the_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BAUMEISTER_RUNS_DIR", str(tmp_path / "elsewhere"))

    assert default_runs_root() == tmp_path / "elsewhere"


def test_the_runs_root_defaults_to_runs_under_the_current_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("BAUMEISTER_RUNS_DIR", raising=False)
    monkeypatch.chdir(tmp_path)

    assert default_runs_root() == tmp_path / "runs"


def test_the_newest_run_is_the_greatest_name(tmp_path: Path, no_harness: None) -> None:
    """By name, not by mtime: a copied runs tree keeps its order.

    Written out of order on purpose, and the older one touched last, so a reader that trusted the
    modification time would pick the wrong one.
    """
    newer = write_run(
        tmp_path, "tower", a_manifest(created_at="2026-09-17T09:00:00-07:00"), a_build()
    )
    older = write_run(
        tmp_path, "hut", a_manifest(created_at="2026-09-16T09:00:00-07:00"), a_build()
    )
    older.manifest_path.touch()

    assert latest_run(tmp_path).path == newer.path


def test_a_same_second_collision_sorts_after_the_run_it_collided_with(
    tmp_path: Path, no_harness: None
) -> None:
    manifest = a_manifest(created_at=STAMPED)
    first = write_run(tmp_path, "hut", manifest, a_build())
    second = write_run(tmp_path, "hut", manifest, a_build())

    assert second.path.name == f"{first.path.name}-2"
    assert latest_run(tmp_path).path == second.path


def test_a_directory_without_a_manifest_is_not_a_run(tmp_path: Path, no_harness: None) -> None:
    run = write_run(tmp_path, "hut", a_manifest(created_at=STAMPED), a_build())
    (tmp_path / "zzz-not-a-run").mkdir()

    assert latest_run(tmp_path).path == run.path


def test_an_empty_or_missing_root_names_the_directory(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()

    for root in (empty, tmp_path / "nowhere"):
        with pytest.raises(NoRun) as raised:
            latest_run(root)
        assert str(root) in str(raised.value)


def test_the_no_run_refusal_names_no_cli_option(tmp_path: Path) -> None:
    """`query` names a run with --run and `render` names one positionally, so the shared refusal
    says neither."""
    with pytest.raises(NoRun) as raised:
        latest_run(tmp_path)

    said = str(raised.value)
    assert "--run" not in said
    assert "name a run directory" in said


def broken_manifest(path: Path, **changed: object) -> Path:
    payload = json.loads(path.read_text(encoding="utf-8"))
    for key, value in changed.items():
        if value is None:
            del payload[key]
        else:
            payload[key] = value
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_a_missing_manifest_names_the_file(tmp_path: Path) -> None:
    with pytest.raises(ManifestInvalid) as raised:
        read_manifest(tmp_path / MANIFEST_NAME)

    assert MANIFEST_NAME in str(raised.value)


def test_a_manifest_that_is_not_json_names_the_file(tmp_path: Path) -> None:
    path = tmp_path / MANIFEST_NAME
    path.write_text("not json", encoding="utf-8")

    with pytest.raises(ManifestInvalid) as raised:
        read_manifest(path)

    assert MANIFEST_NAME in str(raised.value)


def test_a_manifest_that_is_not_utf8_names_the_file(tmp_path: Path) -> None:
    path = tmp_path / MANIFEST_NAME
    path.write_bytes(b'{"schema": 1, "prompt": "caf\xc3')

    with pytest.raises(ManifestInvalid) as raised:
        read_manifest(path)

    assert MANIFEST_NAME in str(raised.value)


@pytest.mark.parametrize(
    "changed",
    [
        {"schema": 2},
        {"schema": "1"},
        {"schema": 1.0},
        {"schema": True},
        {"prompt": None},
        {"seed": "1337"},
        {"data_version": "4903"},
        {"harness": 3},
        {"style": 7},
        {"iterations": "none"},
        {"iterations": [{"index": "1", "directory": "iter_01"}]},
        {"iterations": ["iter_01"]},
    ],
)
def test_a_manifest_that_is_not_schema_one_is_refused(
    tmp_path: Path, no_harness: None, changed: dict[str, object]
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())
    path = broken_manifest(run.manifest_path, **changed)

    with pytest.raises(ManifestInvalid) as raised:
        read_manifest(path)

    assert MANIFEST_NAME in str(raised.value)


def test_a_manifest_that_is_a_list_is_refused(tmp_path: Path) -> None:
    path = tmp_path / MANIFEST_NAME
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(ManifestInvalid) as raised:
        read_manifest(path)

    assert MANIFEST_NAME in str(raised.value)


BLUEPRINT = 'API_VERSION = 1\n\ndef build(b):\n    b.set_block(0, 0, 0, "stone")\n'


def a_blueprint(tmp_path: Path, body: str = BLUEPRINT) -> Path:
    path = tmp_path / "hut.py"
    path.write_text(body, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("index", "expected"), [(1, "iter_01"), (9, "iter_09"), (10, "iter_10"), (100, "iter_100")]
)
def test_an_iteration_is_padded_to_two_digits_and_wider_when_it_must_be(
    index: int, expected: str
) -> None:
    assert iteration_name(index) == expected


def test_an_iteration_leaves_a_renders_directory_and_the_blueprint(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())
    blueprint = a_blueprint(tmp_path)

    iteration = write_iteration(run, FIRST_ITERATION, blueprint)

    assert iteration.path == run.path / "iter_01"
    assert iteration.renders_path == iteration.path / RENDERS_NAME
    assert iteration.renders_path.is_dir()
    assert list(iteration.renders_path.iterdir()) == []
    assert iteration.blueprint_path == iteration.path / BLUEPRINT_NAME
    assert sorted(path.name for path in iteration.path.iterdir()) == sorted(
        (BLUEPRINT_NAME, RENDERS_NAME)
    )


def test_the_blueprint_copy_is_byte_for_byte_the_source_that_was_run(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())
    blueprint = a_blueprint(tmp_path, BLUEPRINT + "# a trailing comment, no trailing newline")

    iteration = write_iteration(run, FIRST_ITERATION, blueprint)

    assert iteration.blueprint_path.read_bytes() == blueprint.read_bytes()


def test_the_iterations_row_round_trips_through_the_manifest(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())
    iteration = write_iteration(run, FIRST_ITERATION, a_blueprint(tmp_path))

    assert iteration.row() == Iteration(index=1, directory="iter_01")

    written = write_run(
        tmp_path / "again", "hut", a_manifest(iterations=(iteration.row(),)), a_build()
    )

    assert read_manifest(written.manifest_path).iterations == (iteration.row(),)


def test_the_latest_iteration_is_the_row_the_manifest_names(
    tmp_path: Path, no_harness: None
) -> None:
    """By the manifest, not by a scan: a directory nobody wrote a row for is not an iteration."""
    run = write_run(tmp_path, "hut", a_manifest(iterations=(Iteration(1, "iter_01"),)), a_build())
    written = write_iteration(run, FIRST_ITERATION, a_blueprint(tmp_path))
    (run.path / "iter_09").mkdir()

    assert latest_iteration(run) == written


def test_the_greatest_index_wins_however_the_rows_are_ordered(
    tmp_path: Path, no_harness: None
) -> None:
    rows = (Iteration(2, "iter_02"), Iteration(1, "iter_01"))
    run = write_run(tmp_path, "hut", a_manifest(iterations=rows), a_build())
    write_iteration(run, 1, a_blueprint(tmp_path))
    second = write_iteration(run, 2, a_blueprint(tmp_path))

    assert latest_iteration(run) == second


def test_a_run_with_an_empty_iteration_list_names_the_manifest(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(), a_build())

    with pytest.raises(NoIteration) as raised:
        latest_iteration(run)

    said = str(raised.value)
    assert MANIFEST_NAME in said
    assert str(run.path) in said


def test_a_row_naming_a_directory_that_is_not_there_names_the_directory(
    tmp_path: Path, no_harness: None
) -> None:
    run = write_run(tmp_path, "hut", a_manifest(iterations=(Iteration(1, "iter_01"),)), a_build())

    with pytest.raises(NoIteration) as raised:
        latest_iteration(run)

    assert "iter_01" in str(raised.value)


def test_a_run_with_no_manifest_at_all_names_the_manifest(tmp_path: Path) -> None:
    with pytest.raises(ManifestInvalid) as raised:
        latest_iteration(RunDirectory(path=tmp_path))

    assert MANIFEST_NAME in str(raised.value)
