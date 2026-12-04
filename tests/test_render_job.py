"""The two JSON shapes the contract is made of, with no Node anywhere near them.

The job going out and the result coming back are the one place a typo becomes a silently wrong
picture, so the reader is tested on what it refuses as much as on what it reads. `tests/test_run.py`
does the same for the manifest, and for the same reason.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

from baumeister.assets import AssetCache
from baumeister.drop import DROP
from baumeister.grid import Grid
from baumeister.render import (
    AIR_NAME,
    IMAGE_SIDE,
    JOB_SCHEMA,
    PIXELS_PER_BLOCK_MAX,
    PIXELS_PER_BLOCK_MIN,
    RENDERER_ENV,
    VIEWS_SCHEMA,
    FailureKind,
    ImageBudget,
    JobResult,
    RendererMissing,
    RenderFailed,
    RenderRetry,
    UntexturedBlock,
    ViewsSidecar,
    job_view,
    renderer_root,
    write_job,
    write_views_json,
)
from baumeister.render.job import as_json
from baumeister.views import BuildSpace, TexturedView, parse_view

GridFactory = Callable[[str], Grid]

HUT_SIZE = (9, 5, 10)
HUT_CELLS = 222
HUT_CUT_CELLS = 141
HUT_DOORS = 2
NAMES = ("iso_045", "cut_y04")
HUT_FENCES = 6
HUT_STANDING = 25
"""The hut's 5x5 interior: the footprint of its one derived room (D17)."""
BELL_SPRITE = "minecraft:entity/bell/bell_body"


def textured(name: str) -> TexturedView:
    view = parse_view(name)
    assert isinstance(view, TexturedView)
    return view


def cache(root: Path) -> AssetCache:
    return AssetCache(root=root, drop=DROP)


def result_payload(
    files: dict[str, Path],
    *,
    unrendered: list[str] | None = None,
    untextured: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    return {
        "schema": JOB_SCHEMA,
        "renderer": "0.1.0",
        "deepslate": "0.27.1",
        "drop": DROP,
        "atlas": {"ms": 91, "sprites": 34, "builds": 1},
        "unrendered": unrendered if unrendered is not None else [],
        "untextured": untextured if untextured is not None else [],
        "views": [
            {
                "name": name,
                "file": str(path),
                "pixels": [693, 693],
                "bytes": 143127,
                "ms": 38 + index,
                "placeholders": 0,
                "downscales": 0,
            }
            for index, (name, path) in enumerate(files.items())
        ],
        "ms": 401,
    }


def test_one_scale_for_every_view_of_one_build() -> None:
    assert ImageBudget.of(HUT_SIZE).pixels_per_block == PIXELS_PER_BLOCK_MAX
    assert ImageBudget.of((200, 40, 200)).pixels_per_block == PIXELS_PER_BLOCK_MIN
    assert ImageBudget.of((3, 3, 3)).pixels_per_block == PIXELS_PER_BLOCK_MAX
    assert ImageBudget.of((64, 8, 64)).pixels_per_block == IMAGE_SIDE // 64


def test_a_view_carries_the_whole_build_as_a_palette_and_positions(
    fixture_grid: GridFactory,
) -> None:
    hut = fixture_grid("hut")
    space = BuildSpace.of(hut)

    view = job_view(hut, textured("iso_045"), space)

    assert view.size == HUT_SIZE
    assert len(view.blocks) == HUT_CELLS
    assert view.palette[0] == AIR_NAME
    assert AIR_NAME not in view.palette[1:]
    assert all(index >= 1 for _, _, _, index in view.blocks)
    assert min(x for x, _, _, _ in view.blocks) == 0
    assert min(y for _, y, _, _ in view.blocks) == 0
    assert min(z for _, _, z, _ in view.blocks) == 0


def test_a_clipped_view_keeps_the_whole_builds_box(fixture_grid: GridFactory) -> None:
    hut = fixture_grid("hut")
    space = BuildSpace.of(hut)

    view = job_view(hut, textured("cut_y04"), space)

    assert len(view.blocks) == HUT_CUT_CELLS
    assert view.size == HUT_SIZE


def test_a_name_asked_for_twice_is_refused(fixture_grid: GridFactory, tmp_path: Path) -> None:
    with pytest.raises(RenderFailed) as refused:
        write_job(
            fixture_grid("hut"),
            ("iso_045", "cut_y04", "iso_045"),
            tmp_path,
            cache=cache(tmp_path),
        )

    assert "'iso_045' is asked for twice" in str(refused.value)
    assert not (tmp_path / "job.json").exists()


def test_the_same_build_writes_the_same_job_bytes(fixture_grid: GridFactory) -> None:
    space = BuildSpace.of(fixture_grid("hut"))
    once = job_view(fixture_grid("hut"), textured("iso_045"), space)
    twice = job_view(fixture_grid("hut"), textured("iso_045"), space)

    assert as_json(once.as_dict()) == as_json(twice.as_dict())


def test_the_job_round_trips_through_json(fixture_grid: GridFactory, tmp_path: Path) -> None:
    job = write_job(fixture_grid("hut"), NAMES, tmp_path, cache=cache(tmp_path))

    payload = json.loads(as_json(job.as_dict()))

    assert payload["schema"] == JOB_SCHEMA
    assert payload["image"]["pixels_per_block"] == PIXELS_PER_BLOCK_MAX
    assert [view["name"] for view in payload["views"]] == list(NAMES)
    assert payload["views"][0]["camera"] == {"kind": "iso", "azimuth": 45, "elevation": 30}
    assert (tmp_path / "job.json").read_text(encoding="utf-8") == as_json(job.as_dict())


def test_the_result_reader_reads_every_field(tmp_path: Path) -> None:
    result = JobResult.of(
        result_payload(
            {"iso_045": tmp_path / "iso_045.png"},
            untextured=[{"block": "minecraft:bell", "textures": [BELL_SPRITE]}],
        )
    )

    assert (result.atlas_ms, result.sprites, result.builds) == (91, 34, 1)
    assert result.ms == 401
    assert result.views[0].file == tmp_path / "iso_045.png"
    assert result.views[0].pixels == (693, 693)
    assert result.views[0].downscales == 0
    assert result.untextured == (UntexturedBlock(name="minecraft:bell", textures=(BELL_SPRITE,)),)


@pytest.mark.parametrize(
    ("broken", "says"),
    [
        ({"schema": 1}, "schema 1"),
        ({"atlas": None}, "atlas"),
        ({"ms": "quick"}, "ms"),
        ({"unrendered": [1]}, "unrendered"),
        ({"untextured": None}, "untextured"),
        ({"untextured": ["minecraft:bell"]}, "untextured"),
        ({"untextured": [{"textures": ["minecraft:entity/bell/bell_body"]}]}, "block"),
        ({"untextured": [{"block": "minecraft:bell"}]}, "textures"),
        ({"untextured": [{"block": "minecraft:bell", "textures": [7]}]}, "textures"),
    ],
)
def test_the_result_reader_refuses_a_payload_by_name(
    tmp_path: Path, broken: dict[str, object], says: str
) -> None:
    payload = result_payload({"iso_045": tmp_path / "iso_045.png"})
    payload.update(broken)

    with pytest.raises(Exception, match=says):
        JobResult.of(payload)


def test_a_view_with_pixels_that_are_not_a_pair_is_refused(tmp_path: Path) -> None:
    payload = result_payload({"iso_045": tmp_path / "iso_045.png"})
    views = cast(list[dict[str, object]], payload["views"])
    views[0]["pixels"] = [693]

    with pytest.raises(Exception, match="pixels"):
        JobResult.of(payload)


def test_the_sidecar_holds_every_fact_d12_asks_for(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    hut = fixture_grid("hut")
    job = write_job(hut, NAMES, tmp_path, cache=cache(tmp_path))
    result = JobResult.of(
        result_payload(
            {name: tmp_path / f"{name}.png" for name in NAMES},
            unrendered=["minecraft:oak_door"],
            untextured=[{"block": "minecraft:oak_fence", "textures": [BELL_SPRITE]}],
        )
    )

    sidecar = ViewsSidecar.of(hut, job, result, directory=tmp_path)
    payload = json.loads(write_views_json(sidecar, tmp_path).read_text(encoding="utf-8"))

    assert payload["schema"] == 1
    assert payload["dimensions"] == {"width": 9, "height": 5, "length": 10}
    assert payload["blocks"] == HUT_CELLS
    assert sum(payload["materials"].values()) == HUT_CELLS
    assert payload["top_materials"][0] == {"name": "minecraft:oak_planks", "count": 112}
    assert payload["unrendered"] == [{"name": "minecraft:oak_door", "count": HUT_DOORS}]
    assert payload["untextured"] == [
        {"name": "minecraft:oak_fence", "count": HUT_FENCES, "textures": [BELL_SPRITE]}
    ]
    assert payload["levels"]["derived"] is True
    assert payload["levels"]["levels"] == [
        {"floor_y": 0, "plan_y": 1, "cut_y": 4, "standing": HUT_STANDING}
    ]
    assert payload["render"] == {
        "atlas_ms": 91,
        "views_ms": 38 + 39,
        "total_ms": 401,
        "wall_ms": None,
        "retries": [],
        "drawn": list(NAMES),
    }
    assert payload["views"]["iso_045"]["file"] == "iso_045.png"
    assert payload["views"]["iso_045"]["clip"] is None
    assert payload["views"]["cut_y04"]["clip"] == {"axis": "y", "coordinate": 4, "side": None}
    assert payload["views"]["cut_y04"]["cells"] == HUT_CUT_CELLS


def test_every_file_in_the_sidecar_is_relative_to_it(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    hut = fixture_grid("hut")
    renders = tmp_path / "renders"
    job = write_job(hut, NAMES, renders, cache=cache(tmp_path))
    result = JobResult.of(result_payload({name: renders / f"{name}.png" for name in NAMES}))

    sidecar = ViewsSidecar.of(hut, job, result, directory=tmp_path)

    assert [record.file for record in sidecar.views.values()] == [
        "renders/iso_045.png",
        "renders/cut_y04.png",
    ]


def test_a_renderer_that_is_not_there_names_the_variable_and_npm_ci(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(RENDERER_ENV, str(tmp_path))

    with pytest.raises(RendererMissing) as missing:
        renderer_root()

    assert RENDERER_ENV in str(missing.value)
    assert "npm ci" in str(missing.value)


def test_the_wall_time_and_the_retries_are_recorded_when_the_caller_measured_them(
    fixture_grid: GridFactory, tmp_path: Path
) -> None:
    """The two fields added on top of D12, which is why the schema number does not move: both
    have a safe default and no reader has to grow a branch."""
    hut = fixture_grid("hut")
    job = write_job(hut, NAMES, tmp_path, cache=cache(tmp_path))
    result = JobResult.of(result_payload({name: tmp_path / f"{name}.png" for name in NAMES}))
    retry = RenderRetry(
        view="cut_y04",
        kind=FailureKind.VIEW,
        message="invalid palette index 9",
        frame="at StructureRenderer",
    )

    sidecar = ViewsSidecar.of(hut, job, result, directory=tmp_path, wall_ms=2980, retries=(retry,))
    payload = json.loads(write_views_json(sidecar, tmp_path).read_text(encoding="utf-8"))

    assert payload["schema"] == VIEWS_SCHEMA
    assert payload["render"]["wall_ms"] == 2980
    assert payload["render"]["retries"] == [
        {
            "view": "cut_y04",
            "kind": "view",
            "message": "invalid palette index 9",
            "frame": "at StructureRenderer",
        }
    ]
