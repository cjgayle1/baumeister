"""The contract end to end: Python writes a job, Node draws it, Python reads it back.

D13's list, and nothing that compares a PNG against a golden. What is asserted about a picture is
what a picture of that build must be true of: it exists, it is a PNG, it is inside the pixel and
byte budget, it is not blank, its dominant colours are the colours of the material it is made of,
and the same job drawn twice on one machine gives the same bytes. Two machines are not expected to
agree; the ledger settled that.

Every test here is marked `render` and takes the `renderer` fixture, so the lane skips whole when
Node or the asset cache is missing and fails whole under BAUMEISTER_REQUIRE_RENDERER.
"""

import json
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

import pytest

from baumeister.assets import AssetCache
from baumeister.block import BlockState
from baumeister.blueprint import load_blueprint, run_blueprint
from baumeister.drop import DROP
from baumeister.finalize import finalize
from baumeister.grid import Grid
from baumeister.registry import default_registry
from baumeister.render import (
    IMAGE_BUDGET_BYTES,
    IMAGE_SIDE,
    JOB_NAME,
    FailureKind,
    Job,
    JobResult,
    RenderFailed,
    ViewsSidecar,
    render_views,
    run_job,
    write_job,
    write_views_json,
)

pytestmark = pytest.mark.render

FIXTURES: Final = Path(__file__).resolve().parent.parent / "fixtures"
SEED: Final = 1
HUT_NAMES: Final = (
    "iso_045",
    "iso_135",
    "iso_225",
    "iso_315",
    "top",
    "cut_y04",
    "sec_z05_s",
)
PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
BACKGROUND: Final = (0xDD, 0xE4, 0xEA)
MAGENTA: Final = (0xFF, 0x00, 0xFF)
DISTINCT_COLOURS: Final = 4
"""What a textured picture holds beyond a flat fill.

Measured on the seven views of the hut rather than guessed: the isometric views hold 44 to 59
colours and the section holds 25, but `top` of a plank roof holds eight, because it is one
material sampled without antialiasing and deepslate shades by face direction. Eight is what a
true picture of this build looks like from above, so the bar that catches a blank or flat-filled
render sits below it rather than at the isometric views' count.
"""

GREY_SPREAD: Final = 24
SOLID_SIDE: Final = 5
CHANNELS: Final = 4

SCRIPT: Final = "baumeister.render.runner.RENDER_SCRIPT"
DEAF_TO_STDERR: Final = ("sh", "-c", 'npm run --silent render -- "$0" 2>/dev/null')
"""The renderer with its stderr thrown away.

Actions run 35401862281 exited 1 from the `render` job with an empty stderr and the reason lost.
What eats it there is not known; this is the condition, reproduced, so the tests below prove the
reason arrives without it.
"""

MERGED_INTO_STDOUT: Final = ("sh", "-c", 'npm run --silent render -- "$0" 2>&1')
"""The renderer with its stderr folded into its stdout.

The condition measured on ubuntu-latest, xvfb 2:21.1.12-1ubuntu1.6: that `xvfb-run` build merges
the child's streams and this box's 2:21.1.22-1ubuntu1 does not. DEAF_TO_STDERR discards stderr,
which leaves one clean JSON line and is why it passed on the runner that failed.
"""

NOISY_STDOUT: Final = (
    "sh",
    "-c",
    'echo "Xvfb: before"; npm run --silent render -- "$0" 2>&1; rc=$?;'
    ' echo "Xvfb: after"; exit $rc',
)
"""The same merge, with a foreign line on either side of the renderer's answer."""


@dataclass(frozen=True)
class Rendered:
    grid: Grid
    job: Job
    result: JobResult
    directory: Path


@dataclass(frozen=True)
class Picture:
    width: int
    height: int
    pixels: bytes

    def colour(self, at: int) -> tuple[int, int, int]:
        offset = at * CHANNELS
        return (self.pixels[offset], self.pixels[offset + 1], self.pixels[offset + 2])

    def colours(self) -> list[tuple[int, int, int]]:
        return [self.colour(at) for at in range(self.width * self.height)]


def read_png(path: Path) -> Picture:
    """Enough of a PNG reader for the assertions below: eight bit RGBA, not interlaced.

    Written here rather than taken as a dependency because the engine writes PNGs and never reads
    one, and a test lane is not a reason to grow the runtime.
    """
    data = path.read_bytes()
    assert data[: len(PNG_SIGNATURE)] == PNG_SIGNATURE, f"{path} is not a PNG"
    header = b""
    body = bytearray()
    at = len(PNG_SIGNATURE)
    while at < len(data):
        length = int.from_bytes(data[at : at + 4], "big")
        kind = data[at + 4 : at + 8]
        if kind == b"IHDR":
            header = data[at + 8 : at + 8 + length]
        elif kind == b"IDAT":
            body += data[at + 8 : at + 8 + length]
        at += 12 + length
    width = int.from_bytes(header[0:4], "big")
    height = int.from_bytes(header[4:8], "big")
    assert (header[8], header[9], header[12]) == (8, 6, 0), f"{path} is not plain 8 bit RGBA"
    pixels = _unfiltered(zlib.decompress(body), width, height)
    return Picture(width=width, height=height, pixels=pixels)


def _unfiltered(raw: bytes, width: int, height: int) -> bytes:
    stride = width * CHANNELS
    previous = bytearray(stride)
    rows: list[bytes] = []
    at = 0
    for _ in range(height):
        kind = raw[at]
        at += 1
        line = bytearray(raw[at : at + stride])
        at += stride
        _unfilter(kind, line, previous, stride)
        rows.append(bytes(line))
        previous = line
    return b"".join(rows)


def _unfilter(kind: int, line: bytearray, previous: bytearray, stride: int) -> None:
    if kind == 0:
        return
    for at in range(stride):
        left = line[at - CHANNELS] if at >= CHANNELS else 0
        upper_left = previous[at - CHANNELS] if at >= CHANNELS else 0
        above = previous[at]
        if kind == 1:
            line[at] = (line[at] + left) & 0xFF
        elif kind == 2:
            line[at] = (line[at] + above) & 0xFF
        elif kind == 3:
            line[at] = (line[at] + ((left + above) >> 1)) & 0xFF
        elif kind == 4:
            line[at] = (line[at] + _paeth(left, above, upper_left)) & 0xFF
        else:
            raise AssertionError(f"filter type {kind} is not one a PNG may carry")


def _paeth(left: int, above: int, upper_left: int) -> int:
    estimate = left + above - upper_left
    distances = (abs(estimate - left), abs(estimate - above), abs(estimate - upper_left))
    if distances[0] <= distances[1] and distances[0] <= distances[2]:
        return left
    return above if distances[1] <= distances[2] else upper_left


def build(state: BlockState) -> Grid:
    grid = Grid()
    grid.fill(0, 0, 0, SOLID_SIDE - 1, SOLID_SIDE - 1, SOLID_SIDE - 1, state)
    return grid


def mean_of_build(picture: Picture) -> tuple[int, int, int]:
    drawn = [colour for colour in picture.colours() if colour != BACKGROUND]
    assert drawn, "the picture is entirely background"
    return (
        round(sum(colour[0] for colour in drawn) / len(drawn)),
        round(sum(colour[1] for colour in drawn) / len(drawn)),
        round(sum(colour[2] for colour in drawn) / len(drawn)),
    )


@pytest.fixture(scope="module")
def hut(tmp_path_factory: pytest.TempPathFactory) -> Rendered:
    """The seven textured D8 names of `fixtures/hut.py`, rendered once for the whole module."""
    directory = tmp_path_factory.mktemp("hut-views")
    grid = finalize(run_blueprint(load_blueprint(FIXTURES / "hut.py"), SEED))
    job, result = render_views(grid, HUT_NAMES, directory, source=f"fixtures/hut.py, seed {SEED}")
    return Rendered(grid=grid, job=job, result=result, directory=directory)


def test_every_name_in_the_d8_table_draws_one_picture(renderer: Path, hut: Rendered) -> None:
    assert [view.name for view in hut.result.views] == list(HUT_NAMES)
    assert hut.result.builds == 1
    for view in hut.result.views:
        assert view.file.is_file(), f"{view.name} wrote no file"
        assert view.file.read_bytes()[:8] == PNG_SIGNATURE
        assert max(view.pixels) <= IMAGE_SIDE, f"{view.name} is {view.pixels}"
        assert view.bytes < IMAGE_BUDGET_BYTES, f"{view.name} is {view.bytes} bytes"


def test_no_picture_is_blank(renderer: Path, hut: Rendered) -> None:
    for view in hut.result.views:
        picture = read_png(view.file)
        colours = picture.colours()
        background = sum(1 for colour in colours if colour == BACKGROUND) / len(colours)
        assert 0.1 < background < 0.95, f"{view.name} is {background} background"
        assert len(set(colours)) > DISTINCT_COLOURS, (
            f"{view.name} holds {len(set(colours))} colours, which is a flat fill and not a build"
        )


def test_a_cobblestone_solid_reads_as_grey(renderer: Path, tmp_path: Path) -> None:
    _, result = render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path)

    for colour in read_png(result.views[0].file).colours():
        if colour == BACKGROUND:
            continue
        assert max(colour) - min(colour) <= GREY_SPREAD, f"{colour} is not a grey"


def test_a_gold_solid_reads_as_gold(renderer: Path, tmp_path: Path) -> None:
    _, result = render_views(build(BlockState("gold_block")), ("iso_045",), tmp_path)

    red, _, blue = mean_of_build(read_png(result.views[0].file))

    assert red > blue, f"gold averages red {red} and blue {blue}"


def test_a_block_with_no_model_is_magenta_and_counted_in_the_sidecar(
    renderer: Path, tmp_path: Path
) -> None:
    grid = Grid()
    grid.fill(0, 0, 0, 2, 0, 2, BlockState("cobblestone"))
    grid.set_block(1, 1, 1, BlockState("chest"))

    job, result = render_views(grid, ("iso_045",), tmp_path)
    sidecar = ViewsSidecar.of(grid, job, result, directory=tmp_path)

    assert result.unrendered == ("minecraft:chest",)
    assert result.views[0].placeholders >= 1
    assert sidecar.unrendered == (("minecraft:chest", 1),)
    assert sidecar.untextured == (), "a block that drew nothing is never also untextured"
    assert MAGENTA in set(read_png(result.views[0].file).colours())


def test_a_bed_and_a_sign_draw_with_their_own_textures(renderer: Path, tmp_path: Path) -> None:
    """The other half of the fidelity gap, closed in P3 step 9. A bed and a sign have models with
    elements, so they draw and never reach `unrendered`. deepslate also lays its own block-entity
    mesh over each of them, and that mesh asks for `entity/bed/...` and `entity/signs/...` sprites
    drop 26.2 does not ship at all. The renderer now draws those as a fully transparent tile, the
    shader discards them, and what the picture shows is the block's own model. Nothing is left on
    `untextured` and there is no checker over either block."""
    registry = default_registry()
    grid = Grid()
    grid.fill(0, 0, 0, 3, 0, 3, BlockState("cobblestone"))
    grid.set_block(1, 1, 1, registry.state("red_bed[facing=north,part=foot]"))
    grid.set_block(3, 1, 3, registry.state("oak_sign[rotation=0]"))

    job, result = render_views(grid, ("iso_045",), tmp_path)
    sidecar = ViewsSidecar.of(grid, job, result, directory=tmp_path)

    assert sidecar.untextured == (), f"{[row.name for row in sidecar.untextured]} lost a sprite"
    assert sidecar.unrendered == ()
    assert result.views[0].placeholders == 0
    colours = set(read_png(result.views[0].file).colours())
    assert MAGENTA not in colours, "the missing-texture checker is still drawn over something"


def test_the_same_job_twice_on_one_machine_is_byte_identical(
    renderer: Path, hut: Rendered, tmp_path: Path
) -> None:
    job, result = render_views(hut.grid, HUT_NAMES, tmp_path, source=hut.job.source)

    for first, second in zip(hut.result.views, result.views, strict=True):
        assert first.name == second.name
        assert first.file.read_bytes() == second.file.read_bytes(), f"{first.name} differs"

    once = _timeless(ViewsSidecar.of(hut.grid, hut.job, hut.result, directory=hut.directory))
    twice = _timeless(ViewsSidecar.of(hut.grid, job, result, directory=tmp_path))

    assert once == twice


def test_the_sidecar_beside_the_renders_reads_back(renderer: Path, hut: Rendered) -> None:
    sidecar = ViewsSidecar.of(hut.grid, hut.job, hut.result, directory=hut.directory)
    written = write_views_json(sidecar, hut.directory)

    payload = json.loads(written.read_text(encoding="utf-8"))

    assert payload["schema"] == 1
    assert list(payload["views"]) == list(HUT_NAMES)
    for name, record in payload["views"].items():
        assert record["file"] == f"{name}.png"
        assert (hut.directory / record["file"]).is_file()
    render = payload["render"]
    assert render["atlas_ms"] >= 0
    assert render["drawn"] == list(HUT_NAMES)
    assert render["views_ms"] <= render["total_ms"], "D18: a part cannot be larger than its whole"
    assert render["atlas_ms"] <= render["total_ms"]
    assert payload["unrendered"] == []
    assert payload["untextured"] == []


def test_a_job_pointed_at_an_empty_cache_is_a_render_failed(renderer: Path, tmp_path: Path) -> None:
    nowhere = AssetCache(root=tmp_path / "nowhere", drop=DROP)

    with pytest.raises(RenderFailed) as failed:
        render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path, cache=nowhere)

    assert "no blockstates" in str(failed.value)


def test_the_reason_survives_a_wrapper_that_eats_stderr(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The regression test for the CI failure: the reason arrives with stderr discarded."""
    monkeypatch.setattr(SCRIPT, DEAF_TO_STDERR)
    nowhere = AssetCache(root=tmp_path / "nowhere", drop=DROP)

    with pytest.raises(RenderFailed) as failed:
        render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path, cache=nowhere)

    assert "no blockstates" in str(failed.value)
    assert failed.value.failure is not None
    assert failed.value.failure.kind is FailureKind.ASSETS


def test_a_view_that_crashes_names_the_view_and_where_it_broke(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A palette index past the end of its palette throws inside the deepslate renderer.

    That constructor is the one the ledger's owed step-5 flake names, so what this asserts is what
    a low-rate crash in the GL stack has to leave behind: the view, the reason, the fault site.
    """
    write_job(build(BlockState("cobblestone")), ("iso_045",), tmp_path)
    path = tmp_path / JOB_NAME
    job = cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))
    view = cast(list[dict[str, object]], job["views"])[0]
    cast(list[list[int]], view["blocks"])[0][3] = len(cast(list[str], view["palette"])) + 5
    path.write_text(json.dumps(job), encoding="utf-8")
    monkeypatch.setattr(SCRIPT, DEAF_TO_STDERR)

    with pytest.raises(RenderFailed) as failed:
        run_job(path)

    failure = failed.value.failure
    assert failure is not None
    assert failure.kind is FailureKind.VIEW
    assert failure.view == "iso_045"
    assert "invalid palette index" in failure.message
    assert failure.stack is not None
    assert "StructureRenderer" in failure.stack
    frame = failure.frame()
    assert frame is not None
    assert frame in str(failed.value), "the fault site never reaches a CI log"


def test_a_good_job_still_comes_back_with_stderr_thrown_away(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The success path did not move onto a channel that is also at risk."""
    monkeypatch.setattr(SCRIPT, DEAF_TO_STDERR)

    _, result = render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path)

    assert [view.name for view in result.views] == ["iso_045"]
    assert result.views[0].file.is_file()


def test_a_renderer_that_says_nothing_on_stdout_still_quotes_stderr(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(SCRIPT, ("sh", "-c", 'echo "the wrapper fell over" >&2; exit 1'))

    with pytest.raises(RenderFailed) as failed:
        render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path)

    assert "exited 1" in str(failed.value)
    assert "it said on stderr: the wrapper fell over" in str(failed.value)
    assert failed.value.failure is None


def test_a_renderer_that_says_nothing_at_all_still_says_so(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(SCRIPT, ("sh", "-c", "exit 1"))

    with pytest.raises(RenderFailed) as failed:
        render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path)

    assert "(nothing)" in str(failed.value)
    assert failed.value.failure is None


def test_the_reason_survives_a_wrapper_that_merges_stderr_into_stdout(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The twin of the stderr-eating test, against the real renderer with the streams merged."""
    monkeypatch.setattr(SCRIPT, MERGED_INTO_STDOUT)
    nowhere = AssetCache(root=tmp_path / "nowhere", drop=DROP)

    with pytest.raises(RenderFailed) as failed:
        render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path, cache=nowhere)

    assert "no blockstates" in str(failed.value)
    assert failed.value.failure is not None
    assert failed.value.failure.kind is FailureKind.ASSETS


def test_a_good_job_survives_noise_merged_into_stdout(
    renderer: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A real render with a foreign line printed on either side of the answer."""
    monkeypatch.setattr(SCRIPT, NOISY_STDOUT)

    _, result = render_views(build(BlockState("cobblestone")), ("iso_045",), tmp_path)

    assert [view.name for view in result.views] == ["iso_045"]
    assert result.views[0].file.is_file()


def _timeless(sidecar: ViewsSidecar) -> str:
    payload = sidecar.as_dict()
    payload["render"] = "timing"
    for record in cast(dict[str, dict[str, object]], payload["views"]).values():
        record["ms"] = "timing"
    return json.dumps(payload, sort_keys=True)
