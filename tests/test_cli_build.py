import json
from dataclasses import dataclass
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from baumeister import run as run_module
from baumeister.block import BlockState
from baumeister.cli import app
from baumeister.drop import DATA_VERSION, DROP
from baumeister.events import read_events
from baumeister.finalize import finalize
from baumeister.grid import Grid
from baumeister.lint import LINT_NAME, LINT_SCHEMA, CheckName
from baumeister.render import VIEWS_NAME
from baumeister.run import (
    BLUEPRINT_NAME,
    EVENTS_NAME,
    MANIFEST_NAME,
    PROMPT_NAME,
    RENDERS_NAME,
    SCHEMATIC_NAME,
    Iteration,
    Manifest,
    RunDirectory,
    new_manifest,
    read_manifest,
)
from baumeister.schematic import read_schematic, relative_cells
from baumeister.studio import ROOTS_NAME
from conftest import PLAIN_HELP_ENV, FakeRenderer, help_text

HUT = Path(__file__).resolve().parent.parent / "fixtures" / "hut.py"
GATE = Path(__file__).resolve().parent.parent / "fixtures" / "gate_p1.py"
HARNESS_VARIABLES = ("BAUMEISTER_HARNESS", "CLAUDECODE", "OPENCODE_PID")
ITERATION_NAME = "iter_01"
FILES = sorted((MANIFEST_NAME, PROMPT_NAME, EVENTS_NAME, SCHEMATIC_NAME, ITERATION_NAME))
ITERATION_FILES = sorted((BLUEPRINT_NAME, RENDERS_NAME, VIEWS_NAME, LINT_NAME))
FIRST_ROW = Iteration(index=1, directory=ITERATION_NAME)
SIDES = ("north", "south", "east", "west")
HUT_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
GATE_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "sec_z09_s")


@pytest.fixture
def no_harness(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in HARNESS_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def runs(tmp_path: Path) -> Path:
    return tmp_path / "runs"


@pytest.fixture(autouse=True)
def renderer_stands_in(fake_renderer: FakeRenderer) -> FakeRenderer:
    """`build` renders now, so every command in this module goes through the fake.

    Autouse rather than named in every signature: the point of the fake is that the whole module
    keeps running on a machine with no Node and no asset cache.
    """
    return fake_renderer


@dataclass(frozen=True)
class Printed:
    """What the command said: the run path, then one line per picture."""

    run: RunDirectory
    renders: tuple[Path, ...]
    stderr: str

    @property
    def iteration(self) -> Path:
        return self.run.path / ITERATION_NAME


def invoke(*arguments: str, env: dict[str, str] | None = None) -> Result:
    return CliRunner().invoke(app, ["build", *arguments], env=env)


def build_command(runs: Path, *arguments: str, blueprint: Path = HUT) -> Printed:
    result = invoke(str(blueprint), "--runs", str(runs), *arguments)
    assert result.exit_code == 0, result.output
    lines = result.stdout.strip().splitlines()
    assert len(lines) > 1, result.output
    return Printed(
        run=RunDirectory(path=Path(lines[0])),
        renders=tuple(Path(line) for line in lines[1:]),
        stderr=result.stderr,
    )


def built(runs: Path, *arguments: str, blueprint: Path = HUT) -> RunDirectory:
    return build_command(runs, *arguments, blueprint=blueprint).run


def replayed(run: RunDirectory) -> Grid:
    grid = Grid()
    for event in read_events(run.events_path):
        grid.set_block(event.x, event.y, event.z, event.state, event.label)
    return grid


def lint_summary(printed: Printed, said: str) -> None:
    """The one line lint says on stderr, checked against the sidecar it wrote (D9)."""
    written = json.loads(printed.iteration.joinpath(LINT_NAME).read_text(encoding="utf-8"))
    assert said.startswith("lint: ")
    assert f"{written['clean']} clean" in said
    assert f"of {written['raw']['cells']} cells" in said
    assert "carve" in said


def has_side(state: BlockState) -> bool:
    return any(state.get(side) == "true" for side in SIDES)


def test_building_the_hut_leaves_a_complete_run_directory(runs: Path, no_harness: None) -> None:
    printed = build_command(runs, "--seed", "7")

    assert printed.run.path.parent == runs
    assert printed.run.path.is_dir()
    assert sorted(path.name for path in printed.run.path.iterdir()) == FILES
    assert sorted(path.name for path in printed.iteration.iterdir()) == ITERATION_FILES
    assert printed.iteration.joinpath(BLUEPRINT_NAME).read_bytes() == HUT.read_bytes()


def test_the_manifest_records_the_defaults(runs: Path, no_harness: None) -> None:
    run = built(runs, "--seed", "7")

    manifest = read_manifest(run.manifest_path)
    assert manifest.schema == 1
    assert manifest.prompt == "hut.py"
    assert manifest.style is None
    assert manifest.seed == 7
    assert manifest.api_version == 1
    assert manifest.data_version == DATA_VERSION
    assert manifest.drop == DROP
    assert manifest.parent is None
    assert manifest.iterations == (FIRST_ROW,)
    assert run.prompt_path.read_text(encoding="utf-8") == "hut.py"


def test_prompt_and_style_are_recorded(runs: Path, no_harness: None) -> None:
    run = built(runs, "--seed", "7", "--prompt", "a small stone hut", "--style", "cottage")

    manifest = read_manifest(run.manifest_path)
    assert manifest.prompt == "a small stone hut"
    assert manifest.style == "cottage"
    assert run.prompt_path.read_text(encoding="utf-8") == "a small stone hut"


def test_a_drawn_seed_is_recorded_and_reproduces_the_build(runs: Path, no_harness: None) -> None:
    first = built(runs)
    seed = read_manifest(first.manifest_path).seed

    second = built(runs, "--seed", str(seed))

    assert type(seed) is int
    assert second.events_path.read_bytes() == first.events_path.read_bytes()


def test_the_schematic_reads_back_as_the_finalized_hut(runs: Path, no_harness: None) -> None:
    run = built(runs, "--seed", "7")

    blocks = dict(read_schematic(run.schematic_path).blocks)
    assert blocks == relative_cells(finalize(replayed(run)))

    states = list(blocks.values())
    assert any(s.name == "minecraft:oak_fence" and has_side(s) for s in states)
    assert any(s.name == "minecraft:glass_pane" and has_side(s) for s in states)
    assert any(
        s.name == "minecraft:oak_stairs" and s.get("shape") not in (None, "straight")
        for s in states
    )
    doors = [s for s in states if s.name == "minecraft:oak_door"]
    assert sorted(s.get("half") or "" for s in doors) == ["lower", "upper"]
    assert len({s.get("hinge") for s in doors}) == 1
    assert doors[0].get("hinge") is not None


def test_the_events_are_what_the_hut_wrote_before_finalizing(runs: Path, no_harness: None) -> None:
    run = built(runs, "--seed", "7")

    events = read_events(run.events_path)
    fences = [event.state for event in events if event.state.name == "minecraft:oak_fence"]
    assert fences
    assert not any(has_side(state) for state in fences)
    assert any(event.state.name == "minecraft:mossy_cobblestone" for event in events)


def test_the_same_seed_gives_identical_bytes(runs: Path, no_harness: None) -> None:
    first = built(runs, "--seed", "7")
    second = built(runs, "--seed", "7")

    assert first.path != second.path
    assert second.events_path.read_bytes() == first.events_path.read_bytes()
    assert second.schematic_path.read_bytes() == first.schematic_path.read_bytes()


def test_different_seeds_give_different_events(runs: Path, no_harness: None) -> None:
    one = built(runs, "--seed", "1")
    two = built(runs, "--seed", "2")

    assert one.events_path.read_bytes() != two.events_path.read_bytes()


@pytest.mark.parametrize(
    ("body", "located"),
    [
        ("API_VERSION = 1\n", False),
        ("API_VERSION = 0\n\ndef build(b):\n    b.set_block(0, 0, 0, 'stone')\n", False),
        ("API_VERSION = 1\n\ndef build(b):\n    b.set_block(0, 0, 0, 'oak_plank')\n", True),
    ],
)
def test_a_refused_blueprint_is_one_line_and_no_run_directory(
    tmp_path: Path, runs: Path, no_harness: None, body: str, located: bool
) -> None:
    blueprint = tmp_path / "broken.py"
    blueprint.write_text(body, encoding="utf-8")

    result = invoke(str(blueprint), "--runs", str(runs), "--seed", "7")

    assert result.exit_code == 1
    assert len(result.stderr.strip().splitlines()) == 1
    assert "broken.py" in result.stderr
    if located:
        assert f"{blueprint}:4:" in result.stderr
    assert "Traceback" not in result.stderr
    assert "Traceback" not in result.stdout
    assert result.stdout == ""
    assert not runs.exists() or list(runs.iterdir()) == []


def test_a_runs_path_under_a_file_is_one_line_and_exit_1(tmp_path: Path, no_harness: None) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")

    result = invoke(str(HUT), "--runs", str(blocker / "runs"), "--seed", "7")

    assert result.exit_code == 1
    assert len(result.stderr.strip().splitlines()) == 1
    assert "blocker" in result.stderr
    assert "Traceback" not in result.stderr
    assert "Traceback" not in result.stdout
    assert result.stdout == ""
    assert not isinstance(result.exception, OSError)
    assert blocker.is_file()


def test_a_blueprint_that_is_not_there_exits_2_and_creates_nothing(
    tmp_path: Path, runs: Path
) -> None:
    result = invoke(str(tmp_path / "nowhere.py"), "--runs", str(runs))

    assert result.exit_code == 2
    assert not runs.exists()


def test_the_help_lists_every_option() -> None:
    """Reads the help text rather than the formatting.

    The help stays rich, because that is what a person sees. The test reads it as one line of
    words, so neither colour nor a wrap can hide an option name.
    """
    result = invoke("--help", env=PLAIN_HELP_ENV)

    assert result.exit_code == 0
    text = help_text(result.stdout)
    for option in ("--seed", "--prompt", "--style", "--runs"):
        assert option in text, text


def test_the_command_prints_the_run_path_and_then_every_render(
    runs: Path, no_harness: None
) -> None:
    printed = build_command(runs, "--seed", "7")

    assert [path.stem for path in printed.renders] == list(HUT_VIEWS)
    for render in printed.renders:
        assert render.parent == printed.iteration / RENDERS_NAME
        assert render.is_file()
    said = printed.stderr.strip().splitlines()
    assert len(said) == 1
    lint_summary(printed, said[0])


def test_a_build_with_no_detected_storey_prints_one_line_fewer(
    runs: Path, no_harness: None
) -> None:
    printed = build_command(runs, "--seed", "1", blueprint=GATE)

    assert [path.stem for path in printed.renders] == list(GATE_VIEWS)


def test_the_retry_notice_goes_to_stderr_and_stdout_stays_the_paths(
    runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    fake_renderer.crash("cut_y04")

    printed = build_command(runs, "--seed", "7")

    assert [path.stem for path in printed.renders] == list(HUT_VIEWS)
    said = printed.stderr.strip().splitlines()
    assert len(said) == 2
    assert "cut_y04" in said[0]
    lint_summary(printed, said[1])


def test_a_renderer_that_keeps_crashing_leaves_no_run_directory(
    runs: Path, no_harness: None, fake_renderer: FakeRenderer
) -> None:
    fake_renderer.crash("cut_y04", times=99)

    result = invoke(str(HUT), "--runs", str(runs), "--seed", "7")

    assert result.exit_code == 1
    said = result.stderr.strip().splitlines()
    assert len(said) == 2, said
    assert "drawing the default set again once" in said[0]
    assert "cut_y04" in said[1]
    assert "Traceback" not in result.stderr
    assert result.stdout == ""
    assert not runs.exists() or list(runs.iterdir()) == []


def test_the_build_writes_lint_json_beside_views_json(runs: Path, no_harness: None) -> None:
    printed = build_command(runs, "--seed", "7")
    written = json.loads(printed.iteration.joinpath(LINT_NAME).read_text(encoding="utf-8"))

    assert written["schema"] == LINT_SCHEMA
    assert sorted(written["checks"]) == sorted(str(name) for name in CheckName)
    assert written["raw"]["share"] == 0.0
    assert written["carve"]["share"] == 0.0


def test_a_blueprint_with_findings_still_exits_zero(runs: Path, no_harness: None) -> None:
    """D9: build never fails on a lint finding, because a failed build is a broken blueprint."""
    result = invoke(str(GATE), "--runs", str(runs), "--seed", "7")

    assert result.exit_code == 0, result.output
    assert "lint:" in result.stderr


def test_a_build_lists_its_runs_root_once(runs: Path, no_harness: None, studio_data: Path) -> None:
    built(runs, "--seed", "7")
    listed = studio_data / ROOTS_NAME
    first = listed.read_bytes()
    stamp = listed.stat().st_mtime_ns

    built(runs, "--seed", "8")

    assert first == f"{runs.resolve()}\n".encode()
    assert listed.read_bytes() == first
    assert listed.stat().st_mtime_ns == stamp


def test_a_list_that_cannot_be_written_is_a_warning_and_the_build_stands(
    runs: Path, no_harness: None, studio_data: Path
) -> None:
    studio_data.write_text("in the way", encoding="utf-8")

    printed = build_command(runs, "--seed", "7")

    assert printed.run.manifest_path.is_file()
    warnings = [line for line in printed.stderr.splitlines() if line.startswith("warning:")]
    assert len(warnings) == 1
    assert str(studio_data / ROOTS_NAME) in warnings[0]
    assert "Traceback" not in printed.stderr


def test_a_list_with_a_stray_byte_still_lets_the_build_stand(
    runs: Path, no_harness: None, studio_data: Path
) -> None:
    listed = studio_data / ROOTS_NAME
    listed.parent.mkdir(parents=True)
    listed.write_bytes(b"/tmp/caf\xe9\n")

    printed = build_command(runs, "--seed", "7")

    assert printed.run.manifest_path.is_file()
    assert not [line for line in printed.stderr.splitlines() if line.startswith("warning:")]
    assert listed.read_bytes() == b"/tmp/caf\xe9\n" + f"{runs.resolve()}\n".encode()


def test_a_failed_build_lists_nothing(
    tmp_path: Path, runs: Path, no_harness: None, studio_data: Path
) -> None:
    blueprint = tmp_path / "broken.py"
    blueprint.write_text("API_VERSION = 1\n\ndef build(b):\n    raise ValueError('no')\n", "utf-8")

    result = invoke(str(blueprint), "--runs", str(runs), "--seed", "7")

    assert result.exit_code == 1
    assert not (studio_data / ROOTS_NAME).exists()


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("missing", "needs a regular manifest.json file"),
        ("invalid", "not readable JSON"),
        ("surrogate", "parent_prompt that cannot be encoded as utf-8"),
        ("symlink", "needs a regular manifest.json file"),
    ],
)
def test_bad_parent_is_refused_before_running_the_blueprint(
    tmp_path: Path, runs: Path, studio_data: Path, problem: str, message: str
) -> None:
    parent = tmp_path / "parent"
    parent.mkdir()
    manifest = parent / MANIFEST_NAME
    if problem == "invalid":
        manifest.write_text("not JSON", encoding="utf-8")
    elif problem == "surrogate":
        payload = new_manifest(prompt="\ud800", seed=1, api_version=1)
        manifest.write_text(json.dumps(payload.as_dict()), encoding="utf-8")
    elif problem == "symlink":
        target = tmp_path / MANIFEST_NAME
        payload = new_manifest(prompt="A hut", seed=1, api_version=1)
        target.write_text(json.dumps(payload.as_dict()), encoding="utf-8")
        manifest.symlink_to(target)
    blueprint = tmp_path / "must_not_run.py"
    blueprint.write_text("raise RuntimeError('blueprint ran')\n", encoding="utf-8")

    result = invoke(str(blueprint), "--runs", str(runs), "--parent", str(parent))

    assert result.exit_code == 1
    assert str(parent) in result.stderr
    assert message in result.stderr
    assert "blueprint ran" not in result.stderr
    assert not runs.exists()
    assert not (studio_data / ROOTS_NAME).exists()


def test_a_build_refuses_a_parent_that_already_points_to_the_output_path(
    tmp_path: Path, runs: Path, studio_data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stamp = "20261130-120000"

    def fixed_stamp(_manifest: Manifest) -> str:
        return stamp

    monkeypatch.setattr(run_module, "_stamp", fixed_stamp)
    output = runs / f"{stamp}-hut"
    parent = tmp_path / "parent"
    parent.mkdir()
    payload = new_manifest(prompt="A hut", seed=1, api_version=1, parent=str(output))
    (parent / MANIFEST_NAME).write_text(json.dumps(payload.as_dict()), encoding="utf-8")

    result = invoke(str(HUT), "--runs", str(runs), "--parent", str(parent))

    assert result.exit_code == 1
    assert f"parent run {parent} already names {output} as its parent" in result.stderr
    assert not runs.exists()
    assert not (studio_data / ROOTS_NAME).exists()
