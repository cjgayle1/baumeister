"""`baumeister render` as a person and an agent drive it.

The wiring only, in the shape of `tests/test_cli_query.py`: exit codes, what lands on stdout
against what lands on stderr, which run is drawn into when none is named, and that every refusal is
one line with no traceback. What the merge does to `views.json` is `tests/test_render_sidecar.py`'s
and `tests/test_render_again.py`'s.
"""

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest
from typer.testing import CliRunner, Result

from baumeister.cli import app
from baumeister.render import VIEWS_NAME
from baumeister.run import MANIFEST_NAME, SCHEMATIC_NAME
from conftest import PLAIN_HELP_ENV, FakeRenderer, help_text

RunFactory = Callable[[str], Path]

HUT_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
ASKED = "iso_090"
NEWER = "99991231-235959-hut"


def invoke(*arguments: str, env: dict[str, str] | None = None) -> Result:
    return CliRunner().invoke(app, ["render", *arguments], env=env)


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


def sidecar(run: Path) -> dict[str, Any]:
    return cast(
        dict[str, Any], json.loads((run / "iter_01" / VIEWS_NAME).read_text(encoding="utf-8"))
    )


def test_a_named_view_lands_in_the_run_and_the_sidecar_says_so(
    rendered_run: RunFactory,
) -> None:
    run = rendered_run("hut")
    before = sidecar(run)

    result = invoke(str(run), "--views", ASKED)

    assert result.exit_code == 0, result.output
    picture = run / "iter_01" / "renders" / f"{ASKED}.png"
    assert result.stdout.splitlines() == [str(run), str(picture)]
    assert picture.is_file()
    after = sidecar(run)
    assert list(after["views"]) == [*HUT_VIEWS, ASKED]
    assert after["views"][ASKED]["file"] == f"renders/{ASKED}.png"
    for field in ("dimensions", "blocks", "materials", "top_materials", "levels"):
        assert after[field] == before[field], field


def test_only_the_pictures_this_call_drew_are_printed(rendered_run: RunFactory) -> None:
    run = rendered_run("hut")

    result = invoke(str(run), "--views", f"{ASKED},cut_y02")

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines() == [
        str(run),
        str(run / "iter_01" / "renders" / f"{ASKED}.png"),
        str(run / "iter_01" / "renders" / "cut_y02.png"),
    ]


def test_a_view_the_build_already_drew_is_replaced_and_nothing_is_appended(
    rendered_run: RunFactory,
) -> None:
    run = rendered_run("hut")

    result = invoke(str(run), "--views", "cut_y04")

    assert result.exit_code == 0, result.output
    assert list(sidecar(run)["views"]) == list(HUT_VIEWS)


def test_with_no_run_the_newest_under_the_environment_root_is_drawn_into(
    rendered_run: RunFactory,
) -> None:
    older = rendered_run("hut")
    newer = _copied(older, NEWER)

    result = invoke("--views", "top", env=at(older.parent))

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[0] == str(newer)
    assert result.stdout.splitlines()[1].startswith(str(newer))


def test_spaces_around_a_name_are_forgiven(rendered_run: RunFactory) -> None:
    run = rendered_run("hut")

    result = invoke(str(run), "--views", f"{ASKED}, cut_y03")

    assert result.exit_code == 0, result.output
    assert list(sidecar(run)["views"]) == [*HUT_VIEWS, ASKED, "cut_y03"]


def test_the_retry_warning_goes_to_stderr_and_the_paths_to_stdout(
    rendered_run: RunFactory, fake_renderer: FakeRenderer
) -> None:
    run = rendered_run("hut")
    fake_renderer.crash(ASKED, times=fake_renderer.attempts + 1)

    result = invoke(str(run), "--views", ASKED)

    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines() == [
        str(run),
        str(run / "iter_01" / "renders" / f"{ASKED}.png"),
    ]
    assert len(result.stderr.strip().splitlines()) == 1
    assert "the views asked for" in result.stderr


def test_a_path_that_is_not_a_run_refuses_with_one_line(tmp_path: Path) -> None:
    said = refused(invoke(str(tmp_path), "--views", "top"))

    assert SCHEMATIC_NAME in said
    assert str(tmp_path) in said


def test_an_empty_runs_root_refuses_and_names_the_directory(tmp_path: Path) -> None:
    root = tmp_path / "runs"
    root.mkdir()

    assert str(root) in refused(invoke("--views", "top", env=at(root)))


def test_a_run_whose_manifest_lists_no_iteration_refuses(run_directory: RunFactory) -> None:
    run = run_directory("hut")

    said = refused(invoke(str(run), "--views", "top"))

    assert MANIFEST_NAME in said
    assert str(run) in said


def test_a_row_naming_a_directory_that_is_not_there_refuses(rendered_run: RunFactory) -> None:
    run = rendered_run("hut")
    shutil.rmtree(run / "iter_01")

    said = refused(invoke(str(run), "--views", "top"))

    assert "iter_01" in said


def test_an_iteration_nobody_has_rendered_into_refuses(rendered_run: RunFactory) -> None:
    run = rendered_run("hut")
    (run / "iter_01" / VIEWS_NAME).unlink()

    assert VIEWS_NAME in refused(invoke(str(run), "--views", "top"))


@pytest.mark.parametrize(
    ("views", "expected"),
    [
        ("nope", "nope"),
        ("iso_45", "iso_45"),
        ("plan_y01", "plan_y01"),
        ("elev_n", "elev_n"),
        ("top,top", "top"),
        ("", "view"),
        (" , ", "view"),
    ],
)
def test_a_view_list_that_cannot_be_drawn_refuses_with_one_line(
    rendered_run: RunFactory, views: str, expected: str
) -> None:
    said = refused(invoke(str(rendered_run("hut")), "--views", views))

    assert expected in said


def test_a_run_that_is_not_there_is_rejected_before_anything_is_read(tmp_path: Path) -> None:
    result = invoke(str(tmp_path / "nowhere"), "--views", "top")

    assert result.exit_code == 2
    assert result.stdout == ""


def test_the_views_option_is_required(rendered_run: RunFactory) -> None:
    result = invoke(str(rendered_run("hut")))

    assert result.exit_code == 2
    assert result.stdout == ""


def test_the_help_names_the_run_argument_and_the_views_option() -> None:
    listed = help_text(CliRunner().invoke(app, ["--help"], env=PLAIN_HELP_ENV).stdout)
    assert "render" in listed, listed

    text = help_text(invoke("--help", env=PLAIN_HELP_ENV).stdout)
    assert "--views" in text, text
    assert "[run]" in text, text
    assert "newest run under ./runs" in text, text


def _copied(source: Path, name: str) -> Path:
    """A second run under a name that sorts above every stamp, so "newest" has something to pick."""
    target = source.parent / name
    shutil.copytree(source, target)
    return target
