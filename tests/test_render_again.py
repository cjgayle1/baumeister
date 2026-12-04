"""Drawing named views again into a directory that has already been rendered.

Driven by `tests/fake_renderer.py` through the `fake_renderer` fixture, in the shape of
`tests/test_render_iteration.py`: no Node, no asset cache, and everything above the subprocess is
the real code. What a merge does to a sidecar's fields is `tests/test_render_sidecar.py`'s; what is
under test here is the second verb, the order it does things in, and what is on disk afterwards.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from baumeister.assets import AssetCache
from baumeister.grid import Grid
from baumeister.render import (
    JOB_NAME,
    VIEWS_NAME,
    RenderError,
    RenderFailed,
    SidecarInvalid,
    render_again,
    render_iteration,
)
from baumeister.views import UnknownView
from conftest import FakeRenderer

GridFactory = Callable[[str], Grid]

HUT_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
REDRAWN = "cut_y04"
APPENDED = "iso_090"


def payload(directory: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads((directory / VIEWS_NAME).read_text(encoding="utf-8")))


def a_rendered_iteration(grid: Grid, tmp_path: Path) -> tuple[Path, Path]:
    """`iter_01/` with the default set drawn into `iter_01/renders/`, as `build` leaves it."""
    iteration = tmp_path / "iter_01"
    renders = iteration / "renders"
    render_iteration(grid, renders, sidecar_directory=iteration, source="fixtures/hut.py, seed 1")
    return iteration, renders


def test_one_named_view_is_redrawn_and_every_other_record_is_left_alone(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    before = payload(iteration)
    (renders / f"{REDRAWN}.png").write_bytes(b"not a png")

    sidecar = render_again(grid, [REDRAWN], renders, sidecar_directory=iteration)

    assert sorted(path.name for path in renders.iterdir()) == sorted(
        [JOB_NAME, *(f"{name}.png" for name in HUT_VIEWS)]
    )
    assert (renders / f"{REDRAWN}.png").read_bytes().startswith(b"\x89PNG")
    after = payload(iteration)
    assert list(after["views"]) == list(HUT_VIEWS)
    for name in HUT_VIEWS:
        if name != REDRAWN:
            assert after["views"][name] == before["views"][name], name
    assert sidecar.views[REDRAWN].bytes == len((renders / f"{REDRAWN}.png").read_bytes())
    assert fake_renderer.attempts == 2


def test_the_build_s_own_facts_are_the_ones_the_build_wrote(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    before = payload(iteration)

    render_again(grid, [REDRAWN], renders, sidecar_directory=iteration)

    after = payload(iteration)
    for field in ("schema", "dimensions", "blocks", "materials", "top_materials", "levels"):
        assert after[field] == before[field], field


def test_the_render_block_describes_the_last_call_and_never_a_part_larger_than_its_whole(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """D18, and the defect that forced it.

    `views_ms` used to be the sum over every view in the file while `atlas_ms`, `total_ms` and
    `wall_ms` were replaced with this call's, so a two-view redraw of the seven-view hut left the
    file reading `atlas_ms 8, views_ms 613, total_ms 213, wall_ms 564`: a part larger than its
    whole, and four numbers that could not all be true of the same thing.
    """
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)

    render_again(grid, [REDRAWN], renders, sidecar_directory=iteration)

    after = payload(iteration)
    render = cast(dict[str, Any], after["render"])
    views = cast(dict[str, Any], after["views"])
    assert render["drawn"] == [REDRAWN]
    assert render["views_ms"] <= render["total_ms"]
    assert render["atlas_ms"] <= render["total_ms"]
    assert render["total_ms"] <= render["wall_ms"]
    assert render["views_ms"] == views[REDRAWN]["ms"]
    assert render["views_ms"] < sum(cast(int, record["ms"]) for record in views.values())
    assert list(views) == list(HUT_VIEWS), "the six records nobody redrew are still there"


def test_a_view_the_default_set_does_not_name_is_appended_and_its_picture_exists(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)

    render_again(grid, [APPENDED, "cut_y02"], renders, sidecar_directory=iteration)

    after = payload(iteration)
    assert list(after["views"]) == [*HUT_VIEWS, APPENDED, "cut_y02"]
    for name in (APPENDED, "cut_y02"):
        assert (renders / f"{name}.png").is_file()
        assert after["views"][name]["file"] == f"renders/{name}.png"


def test_the_job_file_beside_the_pictures_is_the_one_that_drew_the_named_views(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """`job.json` is overwritten on purpose: `views.json` is the record of the directory."""
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)

    render_again(grid, [APPENDED], renders, sidecar_directory=iteration)

    job = cast(dict[str, Any], json.loads((renders / JOB_NAME).read_text(encoding="utf-8")))
    assert [view["name"] for view in cast(list[dict[str, Any]], job["views"])] == [APPENDED]


def test_a_crash_on_the_named_view_costs_two_attempts_and_says_what_it_is_redrawing(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    drawn_by_the_setup = fake_renderer.attempts
    fake_renderer.crash(APPENDED, times=drawn_by_the_setup + 1)
    said: list[str] = []

    sidecar = render_again(
        grid, [APPENDED], renders, sidecar_directory=iteration, report=said.append
    )

    assert fake_renderer.attempts - drawn_by_the_setup == 2
    assert len(said) == 1
    assert APPENDED in said[0]
    assert "the views asked for" in said[0]
    assert "\n" not in said[0]
    assert len(sidecar.retries) == 1
    assert str(sidecar.retries[0].kind) == "view"
    assert (renders / f"{APPENDED}.png").is_file()
    assert len(cast(list[Any], payload(iteration)["render"]["retries"])) == 1


def test_a_wrong_job_is_never_drawn_again(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    drawn_by_the_setup = fake_renderer.attempts
    fake_renderer.crash(APPENDED, kind="job", times=99)
    said: list[str] = []

    with pytest.raises(RenderFailed):
        render_again(grid, [APPENDED], renders, sidecar_directory=iteration, report=said.append)

    assert fake_renderer.attempts - drawn_by_the_setup == 1
    assert said == []
    assert list(payload(iteration)["views"]) == list(HUT_VIEWS)


def test_a_second_crash_fails_the_render_and_leaves_the_sidecar_as_it_was(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    before = (iteration / VIEWS_NAME).read_bytes()
    drawn_by_the_setup = fake_renderer.attempts
    fake_renderer.crash(APPENDED, times=99)

    with pytest.raises(RenderFailed):
        render_again(grid, [APPENDED], renders, sidecar_directory=iteration)

    assert fake_renderer.attempts - drawn_by_the_setup == 2
    assert (iteration / VIEWS_NAME).read_bytes() == before


def test_a_directory_with_no_sidecar_is_refused_before_anything_is_drawn(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    iteration = tmp_path / "iter_01"
    renders = iteration / "renders"

    with pytest.raises(SidecarInvalid) as raised:
        render_again(fixture_grid("hut"), ["top"], renders, sidecar_directory=iteration)

    assert VIEWS_NAME in str(raised.value)
    assert fake_renderer.attempts == 0
    assert not iteration.exists()
    assert not renders.exists()


def test_a_sidecar_that_cannot_be_read_is_refused_before_anything_is_drawn(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    (iteration / VIEWS_NAME).write_text("not json", encoding="utf-8")

    with pytest.raises(SidecarInvalid):
        render_again(grid, ["top"], renders, sidecar_directory=iteration)

    assert fake_renderer.attempts == 1


def test_a_sidecar_drawn_against_another_drop_is_refused_before_the_renderer_is_started(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path, temp_cache: AssetCache
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)
    body = payload(iteration)
    body["drop"] = "1.20"
    (iteration / VIEWS_NAME).write_text(json.dumps(body), encoding="utf-8")
    attempts_so_far = fake_renderer.attempts

    with pytest.raises(RenderError) as raised:
        render_again(grid, ["top"], renders, sidecar_directory=iteration, cache=temp_cache)

    said = str(raised.value)
    assert "1.20" in said
    assert temp_cache.drop in said
    assert fake_renderer.attempts == attempts_so_far


@pytest.mark.parametrize("name", ["nope", "iso_45", "cam_hall"])
def test_a_name_outside_the_grammar_is_refused(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path, name: str
) -> None:
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)

    with pytest.raises(UnknownView):
        render_again(grid, [name], renders, sidecar_directory=iteration)

    assert fake_renderer.attempts == 1


@pytest.mark.parametrize("names", [["plan_y01"], ["elev_n"], ["top", "top"], ["top", "iso_045"]])
def test_the_job_writer_s_own_refusals_still_apply(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path, names: list[str]
) -> None:
    """A flat name and a name asked for twice. The last case is the control: it is drawn."""
    grid = fixture_grid("hut")
    iteration, renders = a_rendered_iteration(grid, tmp_path)

    if names == ["top", "iso_045"]:
        render_again(grid, names, renders, sidecar_directory=iteration)
        assert fake_renderer.attempts == 2
        return

    with pytest.raises(RenderFailed):
        render_again(grid, names, renders, sidecar_directory=iteration)

    assert fake_renderer.attempts == 1


def test_the_sidecar_can_sit_beside_the_pictures(
    fake_renderer: FakeRenderer, fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """`sidecar_directory` defaults to `renders`, as `render_iteration` does."""
    grid = fixture_grid("hut")
    renders = tmp_path / "renders"
    render_iteration(grid, renders)

    render_again(grid, [APPENDED], renders)

    assert payload(renders)["views"][APPENDED]["file"] == f"{APPENDED}.png"
