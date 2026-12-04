import json
from pathlib import Path
from textwrap import dedent

import pytest

from baumeister.blueprint import BlueprintFailed, BlueprintInvalid, load_blueprint, run_blueprint
from baumeister.build import Build
from baumeister.errors import BaumeisterError
from baumeister.events import read_events
from baumeister.finalize import finalize
from baumeister.lint import LINT_NAME, CheckName
from baumeister.pipeline import LINT_WARNING, build_run
from baumeister.render import VIEWS_NAME, RenderFailed
from baumeister.run import (
    BLUEPRINT_NAME,
    EVENTS_NAME,
    MANIFEST_NAME,
    PROMPT_NAME,
    RENDERS_NAME,
    SCHEMATIC_NAME,
    Iteration,
    read_manifest,
)
from baumeister.schematic import read_schematic, relative_cells
from conftest import FakeRenderer

HARNESS_VARIABLES = ("BAUMEISTER_HARNESS", "CLAUDECODE", "OPENCODE_PID")
ITERATION_NAME = "iter_01"
FILES = sorted((MANIFEST_NAME, PROMPT_NAME, EVENTS_NAME, SCHEMATIC_NAME, ITERATION_NAME))
ITERATION_FILES = sorted((BLUEPRINT_NAME, RENDERS_NAME, VIEWS_NAME, LINT_NAME))
FIRST_ROW = Iteration(index=1, directory=ITERATION_NAME)

FENCES = """\
API_VERSION = 1

def build(b):
    b.fill(0, 0, 0, 2, 0, 0, "stone")
    b.set_block(0, 1, 0, "oak_fence")
    b.set_block(1, 1, 0, "oak_fence")
"""


FLOATER = """\
API_VERSION = 1

def build(b):
    b.fill(0, 0, 0, 2, 0, 0, "stone")
    b.set_block(0, 5, 0, "stone")
"""


class ExplodingDelivery(BaumeisterError):
    pass


class Exploding:
    def deliver(self, build: Build, target: Path) -> Path:
        target.write_bytes(b"half")
        raise ExplodingDelivery(f"{target} could not be written")


@pytest.fixture
def no_harness(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in HARNESS_VARIABLES:
        monkeypatch.delenv(name, raising=False)


def blueprint(tmp_path: Path, body: str = FENCES, name: str = "fences.py") -> Path:
    path = tmp_path / name
    path.write_text(dedent(body), encoding="utf-8")
    return path


@pytest.fixture
def runs(tmp_path: Path) -> Path:
    return tmp_path / "runs"


@pytest.fixture(autouse=True)
def renderer_stands_in(fake_renderer: FakeRenderer) -> FakeRenderer:
    """`build` renders now, so every build in this module goes through the fake.

    Autouse rather than named in every signature: the point of the fake is that the whole module
    keeps running on a machine with no Node and no asset cache, and a test that forgot to ask for
    it would fail for a reason that has nothing to do with what it is testing.
    """
    return fake_renderer


def test_a_run_leaves_four_files_and_one_iteration(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3)
    run = result.run

    assert run.path.parent == runs
    assert run.path.name.endswith("-fences")
    assert run.schematic_path == run.path / SCHEMATIC_NAME
    assert run.schematic_path.exists()
    assert sorted(path.name for path in run.path.iterdir()) == FILES
    assert result.iteration.path == run.path / ITERATION_NAME
    assert sorted(path.name for path in result.iteration.path.iterdir()) == ITERATION_FILES
    assert result.views_path == result.iteration.path / VIEWS_NAME
    assert result.views_path.is_file()
    assert result.lint_path == result.iteration.path / LINT_NAME
    assert result.lint_path.is_file()


def test_the_manifest_records_what_was_asked_for(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    run = build_run(
        blueprint(tmp_path), runs_root=runs, seed=11, prompt="a fence", style="rustic"
    ).run

    manifest = read_manifest(run.manifest_path)
    assert manifest.prompt == "a fence"
    assert manifest.style == "rustic"
    assert manifest.seed == 11
    assert manifest.api_version == 1
    assert manifest.parent is None
    assert manifest.iterations == (FIRST_ROW,)
    assert run.prompt_path.read_text(encoding="utf-8") == "a fence"


def test_defaults_are_the_file_name_no_style_and_a_drawn_seed(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    run = build_run(blueprint(tmp_path), runs_root=runs).run

    manifest = read_manifest(run.manifest_path)
    assert manifest.prompt == "fences.py"
    assert manifest.style is None
    assert 0 <= manifest.seed < 2**31
    assert run.prompt_path.read_text(encoding="utf-8") == "fences.py"


def test_the_events_are_the_blueprints_writes_before_finalizing(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    path = blueprint(tmp_path)
    run = build_run(path, runs_root=runs, seed=5).run

    events = read_events(run.events_path)
    assert events == run_blueprint(load_blueprint(path), 5).events
    fences = [event.state for event in events if event.state.name == "minecraft:oak_fence"]
    assert len(fences) == 2
    assert all(state.properties == () for state in fences)


def test_the_schematic_reads_back_as_the_finalized_grid(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    path = blueprint(tmp_path)
    run = build_run(path, runs_root=runs, seed=5).run

    finalized = finalize(run_blueprint(load_blueprint(path), 5))
    read = read_schematic(run.schematic_path)
    assert dict(read.blocks) == relative_cells(finalized)
    assert read.name == "fences"
    assert any(state.get("east") == "true" for state in read.blocks.values())


def test_a_failed_delivery_leaves_no_run_directory(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    with pytest.raises(ExplodingDelivery):
        build_run(blueprint(tmp_path), runs_root=runs, seed=1, delivery=Exploding())

    assert list(runs.iterdir()) == []


def test_an_empty_build_is_refused_before_anything_is_written(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    path = blueprint(tmp_path, "API_VERSION = 1\ndef build(b):\n    pass\n", name="empty.py")

    with pytest.raises(BlueprintInvalid) as caught:
        build_run(path, runs_root=runs, seed=1)

    assert str(caught.value).startswith(f"{path}: ")
    assert not runs.exists()


def test_a_finalizer_failure_names_the_file_and_writes_nothing(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    path = blueprint(
        tmp_path,
        """\
        API_VERSION = 1

        def build(b):
            b.set_block(0, 0, 0, "stone")
            b.set_block(0, 1, 0, "oak_door[half=lower,facing=south]")
        """,
        name="door.py",
    )

    with pytest.raises(BlueprintFailed) as caught:
        build_run(path, runs_root=runs, seed=1)

    assert str(caught.value).startswith(f"{path}: ")
    assert "\n" not in str(caught.value)
    assert not runs.exists()


def test_the_iteration_holds_the_blueprint_that_made_it_byte_for_byte(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    path = blueprint(tmp_path)

    result = build_run(path, runs_root=runs, seed=3)

    assert result.iteration.blueprint_path.read_bytes() == path.read_bytes()


def test_the_manifest_promises_the_iteration_the_run_holds(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3)

    manifest = read_manifest(result.run.manifest_path)
    assert manifest.iterations == (FIRST_ROW,)
    assert result.iteration.row() == FIRST_ROW
    assert (result.run.path / manifest.iterations[0].directory).is_dir()


def test_every_render_is_a_file_in_default_set_order(
    tmp_path: Path, runs: Path, no_harness: None
) -> None:
    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3)

    assert result.renders
    assert [path.stem for path in result.renders] == list(result.views.views)
    for render in result.renders:
        assert render.parent == result.iteration.renders_path
        assert render.is_file()


def test_a_render_that_crashes_twice_removes_the_run_and_its_schematic(
    tmp_path: Path, runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    """D15, with the one guard from the ledger: the retry is spent, and then the run goes."""
    fake_renderer.crash("iso_045", times=99)

    with pytest.raises(RenderFailed):
        build_run(blueprint(tmp_path), runs_root=runs, seed=3)

    assert fake_renderer.attempts == 2
    assert list(runs.iterdir()) == []


def test_a_render_that_crashes_once_still_leaves_a_complete_run(
    tmp_path: Path, runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    fake_renderer.crash("iso_045")
    said: list[str] = []

    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3, report=said.append)

    assert fake_renderer.attempts == 2
    assert [line for line in said if "iso_045" in line]
    assert sorted(path.name for path in result.run.path.iterdir()) == FILES
    assert [retry.view for retry in result.views.retries] == ["iso_045"]


def test_the_build_says_one_line_about_what_lint_found(
    tmp_path: Path, runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    """D9's one-line summary, which is what saves the agent a turn."""
    said: list[str] = []

    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3, report=said.append)

    lines = [line for line in said if line.startswith("lint:")]
    assert len(lines) == 1
    assert "clean" in lines[0]
    assert "raw" in lines[0]
    assert "carve" in lines[0]
    assert result.lint is not None


def test_the_sidecar_holds_the_same_report_the_summary_line_describes(
    tmp_path: Path, runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3)
    written = json.loads(result.lint_path.read_text(encoding="utf-8"))

    assert result.lint is not None
    assert written["clean"] == result.lint.clean
    assert sorted(written["checks"]) == sorted(str(name) for name in CheckName)
    assert written["raw"]["cells"] == len(read_schematic(result.run.schematic_path).blocks)
    assert written["carve"]["cells"] == written["raw"]["cells"]


def test_a_findings_report_never_changes_what_build_leaves_behind(
    tmp_path: Path, runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    """A failed build is a broken blueprint, not a bad one (D9)."""
    result = build_run(blueprint(tmp_path, FLOATER, "floater.py"), runs_root=runs, seed=3)

    assert result.lint is not None
    assert result.lint.check(CheckName.FLOATING_BLOCKS).count == 1
    assert result.lint.raw is not None
    assert result.lint.raw.over
    assert sorted(path.name for path in result.run.path.iterdir()) == FILES


def test_a_lint_that_raises_costs_an_opinion_and_never_the_run(
    tmp_path: Path,
    runs: Path,
    no_harness: None,
    fake_renderer: FakeRenderer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DP37. Everything else inside build_run's try block takes the run with it; lint must not."""

    def explode(*_: object, **__: object) -> None:
        raise RuntimeError("the judge fell over")

    monkeypatch.setattr("baumeister.pipeline.lint_build", explode)
    said: list[str] = []

    result = build_run(blueprint(tmp_path), runs_root=runs, seed=3, report=said.append)

    assert result.run.path.is_dir()
    assert result.lint is None
    assert not result.lint_path.exists()
    assert said[-1] == LINT_WARNING.format(error="the judge fell over")
