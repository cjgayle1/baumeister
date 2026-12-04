"""Reading `views.json` back, and merging one redraw into it.

Plain values: no Node, no subprocess, no run directory. The merge is the whole of step 6's risk
and it is pure, so every rule in the plan's merge table is a test here rather than an assertion
about a file the CLI happened to leave behind.

The sidecars are built the way the engine builds them, through `ViewsSidecar.of` over a job and a
result, so what is under test is the same constructor `build` and `render` both use.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from baumeister.grid import Grid
from baumeister.render import (
    VIEWS_NAME,
    FailureKind,
    Job,
    JobResult,
    RenderRetry,
    UntexturedBlock,
    ViewsSidecar,
    merged,
    read_views_json,
    write_views_json,
)
from baumeister.render.errors import SidecarInvalid
from baumeister.render.job import ImageBudget, RenderFailure, ViewResult, job_view
from baumeister.views import BuildSpace, TexturedView, parse_view

GridFactory = Callable[[str], Grid]

HUT_VIEWS = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
REDRAWN = "cut_y04"
APPENDED = "iso_090"

DRAWN_RENDERER = "1.2.3"
DRAWN_DEEPSLATE = "0.27.1"
DROP = "26.1"
BED_SPRITE = "minecraft:entity/bed/red"
SIGN_SPRITE = "minecraft:entity/signs/oak"


def a_job(grid: Grid, names: tuple[str, ...], out_dir: Path) -> Job:
    space = BuildSpace.of(grid)
    views: list[Any] = []
    for name in names:
        view = parse_view(name)
        assert isinstance(view, TexturedView)
        views.append(job_view(grid, view, space))
    return Job(
        schema=2,
        assets_root="/assets/minecraft",
        drop=DROP,
        out_dir=str(out_dir),
        source="fixtures/hut.py, seed 1",
        image=ImageBudget.of(space.bounds.size),
        views=tuple(views),
    )


def a_result(
    names: tuple[str, ...],
    out_dir: Path,
    *,
    unrendered: tuple[str, ...] = (),
    untextured: tuple[tuple[str, str], ...] = (),
    ms: int = 3,
    atlas_ms: int = 1,
    renderer: str = DRAWN_RENDERER,
) -> JobResult:
    views = tuple(
        ViewResult(
            name=name,
            file=out_dir / f"{name}.png",
            pixels=(64, 64),
            bytes=27,
            ms=ms,
            placeholders=0,
            downscales=0,
        )
        for name in names
    )
    return JobResult(
        schema=2,
        renderer=renderer,
        deepslate=DRAWN_DEEPSLATE,
        drop=DROP,
        atlas_ms=atlas_ms,
        sprites=2,
        builds=1,
        unrendered=unrendered,
        untextured=tuple(
            UntexturedBlock(name=name, textures=(sprite,)) for name, sprite in untextured
        ),
        views=views,
        ms=atlas_ms + ms * len(views),
    )


def a_sidecar(
    grid: Grid,
    names: tuple[str, ...],
    directory: Path,
    *,
    unrendered: tuple[str, ...] = (),
    untextured: tuple[tuple[str, str], ...] = (),
    ms: int = 3,
    atlas_ms: int = 1,
    wall_ms: int = 100,
    renderer: str = DRAWN_RENDERER,
    retries: tuple[RenderRetry, ...] = (),
) -> ViewsSidecar:
    return ViewsSidecar.of(
        grid,
        a_job(grid, names, directory / "renders"),
        a_result(
            names,
            directory / "renders",
            unrendered=unrendered,
            untextured=untextured,
            ms=ms,
            atlas_ms=atlas_ms,
            renderer=renderer,
        ),
        directory=directory,
        wall_ms=wall_ms,
        retries=retries,
    )


def payload(path: Path) -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(path.read_text(encoding="utf-8")))


def test_a_sidecar_reads_back_equal_to_the_one_written(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    sidecar = a_sidecar(
        grid,
        HUT_VIEWS,
        tmp_path,
        unrendered=("minecraft:chest",),
        untextured=(("minecraft:oak_door", BED_SPRITE),),
        retries=(
            RenderRetry(
                view=REDRAWN, kind=FailureKind.VIEW, message="it threw", frame="at renderView"
            ),
        ),
    )

    path = write_views_json(sidecar, tmp_path)

    assert read_views_json(path) == sidecar


def test_writing_what_was_read_gives_identical_bytes(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    sidecar = a_sidecar(
        grid,
        HUT_VIEWS,
        tmp_path,
        unrendered=("minecraft:chest",),
        untextured=(("minecraft:oak_door", BED_SPRITE), ("minecraft:oak_fence", SIGN_SPRITE)),
    )
    first = write_views_json(sidecar, tmp_path)
    original = first.read_bytes()

    again = write_views_json(read_views_json(first), tmp_path)

    assert again.read_bytes() == original


def test_the_two_lists_answer_different_questions_about_one_build(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """D17: one name drew nothing, the other drew the right shape wearing the wrong skin."""
    grid = fixture_grid("hut")
    sidecar = a_sidecar(
        grid,
        HUT_VIEWS,
        tmp_path,
        unrendered=("minecraft:chest",),
        untextured=(("minecraft:oak_door", BED_SPRITE),),
    )

    body = payload(write_views_json(sidecar, tmp_path))

    assert body["unrendered"] == [{"name": "minecraft:chest", "count": 0}]
    assert body["untextured"] == [
        {"name": "minecraft:oak_door", "count": 2, "textures": [BED_SPRITE]}
    ]
    named = {row["name"] for row in body["unrendered"]}
    assert not named & {row["name"] for row in body["untextured"]}


def test_a_sidecar_with_no_level_and_no_retry_round_trips(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """`fixtures/gate_p1.py` is flat: no level is detected and the default set has no cutaway."""
    grid = fixture_grid("gate_p1")
    sidecar = a_sidecar(grid, ("iso_045", "top"), tmp_path, wall_ms=0)

    assert sidecar.levels.levels == ()
    assert read_views_json(write_views_json(sidecar, tmp_path)) == sidecar


def test_the_levels_block_says_which_answer_gave_it(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """A sidecar that reported two levels beside an empty signal and no word on why would be
    the dishonesty the sidecar plan was written to remove (D17)."""
    roomed = a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path)
    flat = a_sidecar(fixture_grid("gate_p1"), ("iso_045", "top"), tmp_path, wall_ms=0)

    assert payload(write_views_json(roomed, tmp_path))["levels"]["derived"] is True
    assert payload(write_views_json(flat, tmp_path))["levels"]["derived"] is False
    assert read_views_json(write_views_json(roomed, tmp_path)).levels.derived


def test_a_views_file_written_before_the_flag_existed_still_reads(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """The safe default the schema number did not have to move for."""
    path = write_views_json(a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path), tmp_path)
    body = payload(path)
    del body["levels"]["derived"]
    path.write_text(json.dumps(body), encoding="utf-8")

    assert not read_views_json(path).levels.derived


def test_a_sidecar_that_nobody_timed_round_trips_with_a_null_wall_time(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    sidecar = ViewsSidecar.of(
        grid,
        a_job(grid, ("top",), tmp_path / "renders"),
        a_result(("top",), tmp_path / "renders"),
        directory=tmp_path,
    )

    path = write_views_json(sidecar, tmp_path)

    assert payload(path)["render"]["wall_ms"] is None
    assert read_views_json(path).wall_ms is None


def test_the_build_s_own_facts_survive_a_redraw_byte_for_byte(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    existing = a_sidecar(grid, HUT_VIEWS, tmp_path)
    before = payload(write_views_json(existing, tmp_path))
    drawn = a_sidecar(grid, (REDRAWN,), tmp_path, ms=9, atlas_ms=4, wall_ms=250)

    after = payload(write_views_json(merged(existing, drawn, grid), tmp_path))

    for field in ("schema", "dimensions", "blocks", "materials", "top_materials", "levels"):
        assert after[field] == before[field], field


def test_a_redraw_replaces_one_record_in_place_and_leaves_the_others_alone(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    existing = a_sidecar(grid, HUT_VIEWS, tmp_path)
    drawn = a_sidecar(grid, (REDRAWN,), tmp_path, ms=9)

    folded = merged(existing, drawn, grid)

    assert list(folded.views) == list(HUT_VIEWS)
    assert folded.views[REDRAWN] == drawn.views[REDRAWN]
    assert folded.views[REDRAWN] != existing.views[REDRAWN]
    for name in HUT_VIEWS:
        if name != REDRAWN:
            assert folded.views[name] == existing.views[name], name


def test_a_view_nobody_had_drawn_is_appended_in_the_order_it_was_asked_for(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    existing = a_sidecar(grid, HUT_VIEWS, tmp_path)
    drawn = a_sidecar(grid, (APPENDED, "cut_y02"), tmp_path)

    folded = merged(existing, drawn, grid)

    assert list(folded.views) == [*HUT_VIEWS, APPENDED, "cut_y02"]


def test_the_view_time_is_the_sum_over_the_views_this_call_drew(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """D18. A sum across calls is not a measurement of anything: it put `views_ms` inside a
    smaller `total_ms` and left the reader no way to tell which field described what."""
    grid = fixture_grid("hut")
    existing = a_sidecar(grid, HUT_VIEWS, tmp_path, ms=3)
    drawn = a_sidecar(grid, (REDRAWN,), tmp_path, ms=9, atlas_ms=4, wall_ms=250)

    folded = merged(existing, drawn, grid)

    assert folded.drawn == (REDRAWN,)
    assert folded.views_ms == 9
    assert folded.views_ms == drawn.views_ms
    assert folded.views_ms <= folded.total_ms
    assert folded.views_ms < sum(record.ms for record in folded.views.values())


def test_the_per_process_times_are_this_call_s_and_not_a_sum_across_calls(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    existing = a_sidecar(grid, HUT_VIEWS, tmp_path, atlas_ms=1, wall_ms=100)
    retry = RenderRetry(
        view=REDRAWN, kind=FailureKind.RENDERER, message="it threw", frame="at makeContext"
    )
    drawn = a_sidecar(grid, (REDRAWN,), tmp_path, ms=9, atlas_ms=4, wall_ms=250, retries=(retry,))

    folded = merged(existing, drawn, grid)

    assert (folded.atlas_ms, folded.total_ms, folded.wall_ms) == (4, drawn.total_ms, 250)
    assert (folded.views_ms, folded.drawn) == (drawn.views_ms, (REDRAWN,))
    assert folded.retries == (retry,)


def test_the_versions_say_what_drew_the_newest_pictures(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    existing = a_sidecar(grid, HUT_VIEWS, tmp_path, renderer="1.0.0")
    drawn = a_sidecar(grid, (REDRAWN,), tmp_path, renderer="2.0.0")

    folded = merged(existing, drawn, grid)

    assert (folded.renderer, folded.deepslate, folded.drop) == ("2.0.0", DRAWN_DEEPSLATE, DROP)


def undrawable(grid: Grid) -> str:
    """A block name the hut holds only above y 4, so `cut_y04` is the one view that hides it."""
    names = {state.name for cell, state in grid.blocks() if cell.y >= 4}
    below = {state.name for cell, state in grid.blocks() if cell.y < 4}
    hidden = sorted(names - below)
    assert hidden, "the fixture no longer has a material that only the roof course holds"
    return hidden[0]


def test_a_name_only_the_redrawn_view_showed_goes_away_when_the_redraw_stops_naming_it(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """The view that showed it is drawn again and comes back clean, so nothing shows it now."""
    grid = fixture_grid("hut")
    roof = undrawable(grid)
    existing = a_sidecar(grid, ("cut_y04",), tmp_path, unrendered=(roof,))
    drawn = a_sidecar(grid, ("cut_y04",), tmp_path, unrendered=())

    assert merged(existing, drawn, grid).unrendered == ()


def test_a_name_a_surviving_view_still_shows_stays(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """`iso_045` is unclipped, so it shows every block and keeps the name in the list."""
    grid = fixture_grid("hut")
    roof = undrawable(grid)
    existing = a_sidecar(grid, ("iso_045", "cut_y04"), tmp_path, unrendered=(roof,))
    drawn = a_sidecar(grid, ("cut_y04",), tmp_path, unrendered=())

    folded = merged(existing, drawn, grid)

    assert folded.unrendered == existing.unrendered


def test_a_clipped_survivor_that_cannot_show_the_name_does_not_keep_it(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """`cut_y04` removes the roof course, so it cannot be the view that keeps a roof name."""
    grid = fixture_grid("hut")
    roof = undrawable(grid)
    existing = a_sidecar(grid, ("iso_045", "cut_y04"), tmp_path, unrendered=(roof,))
    drawn = a_sidecar(grid, ("iso_045",), tmp_path, unrendered=())

    assert merged(existing, drawn, grid).unrendered == ()


def test_a_name_the_redraw_newly_names_is_appended_after_the_ones_that_survive(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    first, second = sorted(materials_of(grid))[:2]
    existing = a_sidecar(grid, ("iso_045", "top"), tmp_path, unrendered=(first,))
    drawn = a_sidecar(grid, ("top",), tmp_path, unrendered=(second, first))

    folded = merged(existing, drawn, grid)

    assert [name for name, _ in folded.unrendered] == [first, second]
    assert dict(folded.unrendered)[second] > 0


def materials_of(grid: Grid) -> set[str]:
    return {state.name for _, state in grid.blocks()}


def test_an_untextured_name_only_the_redrawn_view_showed_goes_away(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    roof = undrawable(grid)
    existing = a_sidecar(grid, ("cut_y04",), tmp_path, untextured=((roof, BED_SPRITE),))
    drawn = a_sidecar(grid, ("cut_y04",), tmp_path, untextured=())

    assert merged(existing, drawn, grid).untextured == ()


def test_an_untextured_name_a_surviving_view_still_shows_stays_with_its_sprites(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    roof = undrawable(grid)
    existing = a_sidecar(grid, ("iso_045", "cut_y04"), tmp_path, untextured=((roof, BED_SPRITE),))
    drawn = a_sidecar(grid, ("cut_y04",), tmp_path, untextured=())

    folded = merged(existing, drawn, grid)

    assert folded.untextured == existing.untextured
    assert folded.untextured[0].textures == (BED_SPRITE,)


def test_an_untextured_name_the_redraw_newly_names_is_appended_after_the_survivors(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    first, second = sorted(materials_of(grid))[:2]
    existing = a_sidecar(grid, ("iso_045", "top"), tmp_path, untextured=((first, BED_SPRITE),))
    drawn = a_sidecar(
        grid, ("top",), tmp_path, untextured=((second, SIGN_SPRITE), (first, SIGN_SPRITE))
    )

    folded = merged(existing, drawn, grid)

    assert [row.name for row in folded.untextured] == [first, second]
    assert folded.untextured[0].textures == (SIGN_SPRITE,), "a redrawn name takes this call's"
    assert folded.untextured[1].count > 0


def test_a_redraw_that_changes_nothing_leaves_the_file_byte_identical_but_for_the_timings(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    grid = fixture_grid("hut")
    roof = undrawable(grid)
    sill = sorted(materials_of(grid))[0]
    existing = a_sidecar(
        grid, HUT_VIEWS, tmp_path, unrendered=(roof,), untextured=((sill, BED_SPRITE),)
    )
    before = payload(write_views_json(existing, tmp_path))
    drawn = a_sidecar(
        grid, (REDRAWN,), tmp_path, unrendered=(roof,), untextured=((sill, BED_SPRITE),)
    )

    after = payload(write_views_json(merged(existing, drawn, grid), tmp_path))

    assert after["unrendered"] == before["unrendered"]
    assert after["untextured"] == before["untextured"]
    assert after["views"] == before["views"]
    assert after["render"]["total_ms"] == drawn.total_ms
    assert after["render"]["views_ms"] == drawn.views_ms
    assert after["render"]["drawn"] == [REDRAWN]


def broken(path: Path, **changed: object) -> Path:
    body = payload(path)
    for key, value in changed.items():
        if value is None:
            del body[key]
        else:
            body[key] = value
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def test_a_missing_sidecar_names_the_file(tmp_path: Path) -> None:
    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(tmp_path / VIEWS_NAME)

    assert VIEWS_NAME in str(raised.value)


def test_a_sidecar_that_is_not_json_names_the_file(tmp_path: Path) -> None:
    path = tmp_path / VIEWS_NAME
    path.write_text("not json", encoding="utf-8")

    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(path)

    assert VIEWS_NAME in str(raised.value)


def test_a_sidecar_that_is_a_list_is_refused(tmp_path: Path) -> None:
    path = tmp_path / VIEWS_NAME
    path.write_text("[]", encoding="utf-8")

    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(path)

    assert VIEWS_NAME in str(raised.value)


@pytest.mark.parametrize(
    ("changed", "named"),
    [
        ({"schema": 2}, "schema"),
        ({"schema": "1"}, "schema"),
        ({"schema": True}, "schema"),
        ({"drop": None}, "drop"),
        ({"renderer": 7}, "renderer"),
        ({"blocks": "222"}, "blocks"),
        ({"dimensions": [9, 5, 10]}, "dimensions"),
        ({"dimensions": {"width": 9, "height": 5}}, "length"),
        ({"materials": {"minecraft:stone": "4"}}, "materials"),
        ({"levels": {"threshold": 4, "signal": [1], "levels": "none"}}, "levels"),
        ({"levels": {"threshold": 4, "signal": ["1"], "levels": []}}, "signal"),
        ({"levels": {"threshold": 4, "signal": [1], "levels": [{"floor_y": 0}]}}, "plan_y"),
        ({"unrendered": {"minecraft:chest": 1}}, "unrendered"),
        ({"unrendered": [{"name": "minecraft:chest"}]}, "count"),
        ({"untextured": None}, "untextured"),
        ({"untextured": ["minecraft:bell"]}, "untextured"),
        ({"untextured": [{"count": 1, "textures": [BED_SPRITE]}]}, "name"),
        ({"untextured": [{"name": "minecraft:bell", "textures": [BED_SPRITE]}]}, "count"),
        ({"untextured": [{"name": "minecraft:bell", "count": 1}]}, "textures"),
        ({"untextured": [{"name": "minecraft:bell", "count": 1, "textures": [7]}]}, "textures"),
        ({"render": None}, "render"),
        ({"render": {"atlas_ms": 1}}, "views_ms"),
        (
            {
                "render": {
                    "atlas_ms": 1,
                    "views_ms": 3,
                    "total_ms": 4,
                    "wall_ms": 100,
                    "retries": [],
                }
            },
            "drawn",
        ),
        ({"views": []}, "views"),
    ],
)
def test_a_sidecar_that_is_not_the_shape_written_names_the_field(
    fixture_grid: GridFactory, tmp_path: Path, changed: dict[str, object], named: str
) -> None:
    path = write_views_json(a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path), tmp_path)

    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(broken(path, **changed))

    said = str(raised.value)
    assert named in said
    assert VIEWS_NAME in said


@pytest.mark.parametrize("kind", ["retry", "", None], ids=["not-a-kind", "empty", "null"])
def test_a_retry_kind_outside_the_four_failure_kinds_is_refused(
    fixture_grid: GridFactory, tmp_path: Path, kind: object
) -> None:
    path = write_views_json(a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path), tmp_path)
    body = payload(path)
    body["render"]["retries"] = [
        {"view": REDRAWN, "kind": kind, "message": "it threw", "frame": None}
    ]
    path.write_text(json.dumps(body), encoding="utf-8")

    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(path)

    said = str(raised.value)
    assert "kind" in said
    assert "render.retries" in said


@pytest.mark.parametrize("name", ["nope", "iso_45", "plan_y01", "elev_n", "cam_hall"])
def test_a_view_key_the_grammar_does_not_know_is_refused(
    fixture_grid: GridFactory, tmp_path: Path, name: str
) -> None:
    path = write_views_json(a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path), tmp_path)
    body = payload(path)
    body["views"] = {name: body["views"][REDRAWN]}
    path.write_text(json.dumps(body), encoding="utf-8")

    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(path)

    said = str(raised.value)
    assert name in said
    assert VIEWS_NAME in said


@pytest.mark.parametrize(
    ("changed", "named"),
    [
        ({"file": None}, "file"),
        ({"pixels": [64]}, "pixels"),
        ({"pixels": ["64", 64]}, "pixels"),
        ({"bytes": 1.5}, "bytes"),
        ({"cells": None}, "cells"),
    ],
)
def test_a_view_record_that_is_not_the_shape_written_names_the_view_and_the_field(
    fixture_grid: GridFactory, tmp_path: Path, changed: dict[str, object], named: str
) -> None:
    path = write_views_json(a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path), tmp_path)
    body = payload(path)
    record = cast(dict[str, Any], body["views"][REDRAWN])
    for key, value in changed.items():
        if value is None:
            del record[key]
        else:
            record[key] = value
    path.write_text(json.dumps(body), encoding="utf-8")

    with pytest.raises(SidecarInvalid) as raised:
        read_views_json(path)

    said = str(raised.value)
    assert named in said
    assert f"views.{REDRAWN}" in said


def test_a_camera_or_a_clip_in_the_file_is_not_believed(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """D-P6: the name is the view's identity, so `camera` and `clip` are re-derived from it."""
    path = write_views_json(a_sidecar(fixture_grid("hut"), HUT_VIEWS, tmp_path), tmp_path)
    body = payload(path)
    record = cast(dict[str, Any], body["views"][REDRAWN])
    record["camera"] = {"kind": "top", "azimuth": 999, "elevation": -7}
    record["clip"] = None
    path.write_text(json.dumps(body), encoding="utf-8")

    read = read_views_json(path).views[REDRAWN]

    assert (read.camera.azimuth, read.camera.elevation) == (45, 30)
    assert read.clip is not None
    assert (str(read.clip.axis), read.clip.coordinate) == ("y", 4)


def test_a_failure_that_becomes_a_retry_keeps_its_kind_through_the_round_trip(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    for kind in FailureKind:
        retry = RenderRetry.of(
            RenderFailure(kind=kind, message="it threw", view=REDRAWN, stack=None)
        )
        sidecar = a_sidecar(fixture_grid("hut"), ("top",), tmp_path, retries=(retry,))

        assert read_views_json(write_views_json(sidecar, tmp_path)).retries == (retry,)
