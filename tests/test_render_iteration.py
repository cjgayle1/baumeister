"""Filling a directory with the default set, and what happens when a draw crashes.

Driven by `tests/fake_renderer.py` through the `fake_renderer` fixture, so there is no Node and
no asset cache anywhere in here and everything above the subprocess is the real code. The retry
rule is proved in all four of its cases: no crash, one crash then success, two crashes, and a
wrong-input failure that is never retried.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from baumeister.grid import Grid
from baumeister.render import JOB_NAME, VIEWS_NAME, RenderFailed, render_iteration
from baumeister.views import EmptyBuild
from conftest import FakeRenderer

GridFactory = Callable[[str], Grid]

HUT_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
CRASHED = "cut_y04"


def sidecar_payload(directory: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((directory / VIEWS_NAME).read_text(encoding="utf-8")))


def test_the_default_set_lands_beside_a_sidecar_that_names_every_picture(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    renders = tmp_path / "renders"

    sidecar = render_iteration(grid, renders, source="fixtures/hut.py, seed 1")

    assert sorted(path.name for path in renders.iterdir()) == sorted(
        [JOB_NAME, VIEWS_NAME, *(f"{name}.png" for name in HUT_VIEWS)]
    )
    payload = sidecar_payload(renders)
    assert payload["schema"] == 1
    assert list(payload["views"]) == list(HUT_VIEWS)
    assert payload["renderer"] == "fake"
    assert isinstance(payload["render"]["wall_ms"], int)
    assert payload["render"]["wall_ms"] >= 0
    assert payload["render"]["retries"] == []
    assert sidecar.retries == ()
    assert fake_renderer.attempts == 1


def test_the_sidecar_can_sit_one_level_above_the_pictures(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """D10's layout: the pictures in `iter_01/renders/` and `views.json` in `iter_01/`."""
    iteration = tmp_path / "iter_01"
    renders = iteration / "renders"

    render_iteration(fixture_grid("hut"), renders, sidecar_directory=iteration)

    payload = sidecar_payload(iteration)
    for name, record in cast(dict[str, dict[str, Any]], payload["views"]).items():
        assert record["file"] == f"renders/{name}.png"
        assert (iteration / cast(str, record["file"])).is_file()


def test_a_view_that_crashes_once_is_drawn_again_and_recorded(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    fake_renderer.crash(CRASHED)
    renders = tmp_path / "renders"
    said: list[str] = []

    sidecar = render_iteration(fixture_grid("hut"), renders, report=said.append)

    assert fake_renderer.attempts == 2
    assert len(sidecar.retries) == 1
    retry = sidecar.retries[0]
    assert retry.view == CRASHED
    assert str(retry.kind) == "view"
    assert retry.frame is not None and retry.frame.startswith("at ")
    assert len(said) == 1
    assert CRASHED in said[0]
    assert "the default set" in said[0]
    assert "\n" not in said[0]
    for name in HUT_VIEWS:
        assert (renders / f"{name}.png").is_file()
    assert sidecar_payload(renders)["render"]["retries"] == [
        {
            "view": CRASHED,
            "kind": "view",
            "message": retry.message,
            "frame": retry.frame,
        }
    ]


def test_a_view_that_crashes_twice_fails_the_render_after_two_attempts(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    fake_renderer.crash(CRASHED, times=99)
    renders = tmp_path / "renders"

    with pytest.raises(RenderFailed) as failed:
        render_iteration(fixture_grid("hut"), renders)

    assert fake_renderer.attempts == 2
    assert CRASHED in str(failed.value)
    assert not (renders / VIEWS_NAME).exists()


@pytest.mark.parametrize("kind", ["job", "assets"])
def test_a_wrong_input_is_never_drawn_again(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path, kind: str
) -> None:
    """A job or an install that is wrong fails the second attempt identically, more slowly."""
    fake_renderer.crash(CRASHED, kind=kind, times=99)
    said: list[str] = []

    with pytest.raises(RenderFailed):
        render_iteration(fixture_grid("hut"), tmp_path / "renders", report=said.append)

    assert fake_renderer.attempts == 1
    assert said == []


def test_a_renderer_crash_with_no_named_view_still_earns_its_one_redraw(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    fake_renderer.crash(CRASHED, kind="renderer")
    said: list[str] = []

    sidecar = render_iteration(fixture_grid("hut"), tmp_path / "renders", report=said.append)

    assert fake_renderer.attempts == 2
    assert str(sidecar.retries[0].kind) == "renderer"
    assert len(said) == 1


def test_an_empty_build_is_refused_before_the_renderer_is_started(
    fake_renderer: FakeRenderer, tmp_path: Path
) -> None:
    with pytest.raises(EmptyBuild):
        render_iteration(Grid(), tmp_path / "renders")

    assert fake_renderer.attempts == 0
