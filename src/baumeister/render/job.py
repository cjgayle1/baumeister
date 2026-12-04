"""The wire between Python and Node, both directions, in one file.

This mirrors `renderer/src/job.ts` name for name on purpose. Two languages hold one contract, and
putting both directions of it in one file on each side is what makes a change to one obviously a
change to the other. The schema number is checked at both ends: a job file written against the
spike's schema 1 is refused rather than half-rendered, which is the rule `run.py` already states
for the manifest.

Three things in the shape are decisions rather than data.

Every view carries the **whole build's** size and positions in the whole build's build space,
even when its block list has been clipped. Node fits the camera to that size, so two views taken
with one camera get one frame and one pixel size, and a cutaway lands exactly on top of its
isometric view. It is the textured twin of the rule `views/projection.py` already makes for the
flat drawings, and it costs nothing: a mostly empty box is cheap.

The **image budget is one number for the whole job**, picked from the build's own dimensions, so
every view of one build is drawn at one scale. Python picks the scale and Node turns it into a
pixel count, because only Node knows the rotated bounding box a camera projects, and a second
implementation of that in the package D11 says must not know about cameras would drift.

The result's `unrendered` is **job level and carries block names**. The resources are loaded once
for the whole job, so an undrawable block is a fact about the job rather than about a picture, and
a chest facing north and a chest facing south are one undrawable block. Counting them belongs to
whoever holds the build (`render/sidecar.py`): per-view counts would count one chest once per
picture.

`untextured` is the same shape for the other half of the fidelity gap (D17). A block whose model
carries elements draws, so it never reaches `unrendered`, but a sprite its meshes ask for can still
miss the atlas and come back as the missing-texture checker. That block wears the wrong skin on the
right geometry, and only this list says so. The two are never folded together: one drew nothing,
the other drew the right shape wrongly, and a name is never on both.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final, cast

from baumeister.grid import AIR, Grid
from baumeister.render.errors import RenderFailed
from baumeister.views import BuildSpace, Camera, TexturedView, clipped

JOB_SCHEMA: Final = 2
IMAGE_SIDE: Final = 1024
"""The longest side any textured image is allowed.

The harness allows 2000 px and 500 KB (`docs/10-harness.md`); measured, the hut at 1024 px is
348 KB of that budget, so 2000 px would break the byte half of the same sentence long before the
pixel half. 1024 satisfies both with room to spare.
"""

PIXELS_PER_BLOCK_MIN: Final = 8
PIXELS_PER_BLOCK_MAX: Final = 48
IMAGE_BUDGET_BYTES: Final = 500 * 1024
AIR_NAME: Final = AIR.name

ENCODING: Final = "utf-8"
INDENT: Final = 2
FRAME_LIMIT: Final = 200
FRAME_PREFIX: Final = "at "

_NUMBER_ARRAY: Final = re.compile(r"\[[\s\d,\-]*\]")


@dataclass(frozen=True)
class ImageBudget:
    """What every image of one build is sized and capped by."""

    pixels_per_block: int
    max_side: int
    budget_bytes: int

    @classmethod
    def of(cls, size: tuple[int, int, int]) -> ImageBudget:
        """The ledger's rule: one scale for every view of one build, so two views overlay; a
        longest side at or under IMAGE_SIDE; a floor of eight pixels a block.

        The ceiling of PIXELS_PER_BLOCK_MAX stops a nine-block hut being drawn at absurd
        magnification, and is three times a block texture's own sixteen pixels.
        """
        return cls(
            pixels_per_block=min(
                max(IMAGE_SIDE // max(size), PIXELS_PER_BLOCK_MIN), PIXELS_PER_BLOCK_MAX
            ),
            max_side=IMAGE_SIDE,
            budget_bytes=IMAGE_BUDGET_BYTES,
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "pixels_per_block": self.pixels_per_block,
            "max_side": self.max_side,
            "budget_bytes": self.budget_bytes,
        }


@dataclass(frozen=True)
class JobView:
    """One picture's worth of work: a camera, a box, and what is in it."""

    name: str
    camera: Camera
    size: tuple[int, int, int]
    """The WHOLE build, never the clipped grid, so a cutaway overlays its isometric view."""

    palette: tuple[str, ...]
    blocks: tuple[tuple[int, int, int, int], ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "camera": {
                "kind": str(self.camera.kind),
                "azimuth": self.camera.azimuth,
                "elevation": self.camera.elevation,
            },
            "size": list(self.size),
            "palette": list(self.palette),
            "blocks": [list(row) for row in self.blocks],
        }


@dataclass(frozen=True)
class Job:
    """What one run of the renderer is asked to do."""

    schema: int
    assets_root: str
    drop: str
    out_dir: str
    source: str | None
    image: ImageBudget
    views: tuple[JobView, ...]

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {"schema": self.schema}
        if self.source is not None:
            payload["source"] = self.source
        payload["assets_root"] = self.assets_root
        payload["drop"] = self.drop
        payload["out_dir"] = self.out_dir
        payload["image"] = self.image.as_dict()
        payload["views"] = [view.as_dict() for view in self.views]
        return payload


@dataclass(frozen=True)
class ViewResult:
    """What came back about one picture."""

    name: str
    file: Path
    pixels: tuple[int, int]
    bytes: int
    ms: int
    placeholders: int
    downscales: int
    """How many times the image was halved to fit the byte budget. Above zero says the cap of
    IMAGE_SIDE was optimistic for this build."""


@dataclass(frozen=True)
class UntexturedBlock:
    """A block that drew its own geometry wearing the atlas's missing-texture checker.

    Its model carries elements, so the renderer draws it and it never reaches `unrendered`. What
    it does not have is its textures: some sprite one of its meshes asks for is not in the atlas,
    and deepslate answers every unknown id with slot 0, which holds the magenta and black checker.
    """

    name: str
    textures: tuple[str, ...]
    """The sprite ids the block's meshes asked for and the atlas does not hold."""


@dataclass(frozen=True)
class JobResult:
    """What came back about the whole run."""

    schema: int
    renderer: str
    deepslate: str
    drop: str
    atlas_ms: int
    sprites: int
    builds: int
    """How many times the texture atlas was built. One per process is the contract (D11)."""

    unrendered: tuple[str, ...]
    untextured: tuple[UntexturedBlock, ...]
    views: tuple[ViewResult, ...]
    ms: int

    @classmethod
    def of(cls, payload: object) -> JobResult:
        """Reads what the renderer printed.

        Strict, and by name: stdout is the one place a typo becomes a silent wrong picture, so a
        schema that is not JOB_SCHEMA, a missing field or a field of the wrong type is a
        RenderFailed naming the field rather than a half-read result.
        """
        fields = _object(payload, "the result")
        _check_schema(fields)
        atlas = _object(fields.get("atlas"), "atlas")
        return cls(
            schema=JOB_SCHEMA,
            renderer=_string(fields, "renderer"),
            deepslate=_string(fields, "deepslate"),
            drop=_string(fields, "drop"),
            atlas_ms=_integer(atlas, "ms", "atlas"),
            sprites=_integer(atlas, "sprites", "atlas"),
            builds=_integer(atlas, "builds", "atlas"),
            unrendered=_strings(fields, "unrendered"),
            untextured=tuple(_untextured(row) for row in _list(fields, "untextured")),
            views=tuple(_view(row) for row in _list(fields, "views")),
            ms=_integer(fields, "ms"),
        )


class FailureKind(StrEnum):
    """The four places a throw in the renderer can come from.

    Spelled the same as `ErrorKind` in `renderer/src/job.ts`. `VIEW` is the one that earns its
    keep: one picture that crashed can be drawn again, and a job that is wrong cannot.
    """

    JOB = "job"
    ASSETS = "assets"
    VIEW = "view"
    RENDERER = "renderer"


@dataclass(frozen=True)
class RenderFailure:
    """The renderer's own account of why it stopped, read off stdout."""

    kind: FailureKind
    message: str
    view: str | None
    stack: str | None

    @classmethod
    def of(cls, payload: object) -> RenderFailure | None:
        """This payload read as a failure, or None when it is not one.

        Tolerant where `JobResult.of` is strict. A reason that cannot be parsed puts the caller
        back where it started, so an unreadable field becomes part of the message rather than an
        exception, and only `ok is False` decides that this is a failure at all.
        """
        if not isinstance(payload, dict):
            return None
        fields = cast(dict[str, object], payload)
        if fields.get("ok") is not False:
            return None
        error = fields.get("error")
        if not isinstance(error, dict):
            return cls(kind=FailureKind.RENDERER, message=repr(fields), view=None, stack=None)
        reason = cast(dict[str, object], error)
        return cls(
            kind=_kind(reason.get("kind")),
            message=_said(reason.get("message")) or repr(fields),
            view=_said(reason.get("view")) or None,
            stack=_said(reason.get("stack")) or None,
        )

    def frame(self) -> str | None:
        """The first `at ...` line of the stack, trimmed to FRAME_LIMIT.

        One line, because `BaumeisterError` promises the CLI turns a message into one line on
        stderr. It is enough to name the fault site, which is what a low-rate crash in the GL
        stack needs from a CI log.
        """
        if self.stack is None:
            return None
        for line in self.stack.splitlines():
            stripped = line.strip()
            if stripped.startswith(FRAME_PREFIX):
                return stripped[:FRAME_LIMIT]
        return None


def _kind(value: object) -> FailureKind:
    try:
        return FailureKind(value)
    except ValueError:
        return FailureKind.RENDERER


def _said(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def job_view(grid: Grid, view: TexturedView, space: BuildSpace) -> JobView:
    """One view's payload: the view's clipped grid as a palette plus positions.

    The palette is `minecraft:air` at index 0, then every distinct state ascending by string, so
    the same grid always produces the same job bytes and a diff of two jobs is a diff of two
    builds. Air is never a position: air is absence in the grid, and it would be a magenta cube
    in the renderer if it ever reached one.
    """
    cells = clipped(grid, view)
    states = sorted({str(state) for _, state in cells.blocks()})
    palette = (AIR_NAME, *(state for state in states if state != AIR_NAME))
    index = {state: at for at, state in enumerate(palette)}
    blocks = tuple(
        (
            cell.x - space.bounds.min.x,
            cell.y - space.bounds.min.y,
            cell.z - space.bounds.min.z,
            index[str(state)],
        )
        for cell, state in cells.blocks()
    )
    return JobView(
        name=view.name, camera=view.camera, size=space.bounds.size, palette=palette, blocks=blocks
    )


def as_json(payload: dict[str, object]) -> str:
    """The job as a file: two-space indented, with every row of numbers on one line.

    An indented job file is worth reading by hand, which is the point of leaving it beside the
    pictures, but one number a line turns a thirty-block build into a hundred thousand lines.
    """
    text = json.dumps(payload, indent=INDENT, ensure_ascii=False)
    return _NUMBER_ARRAY.sub(_one_line, text) + "\n"


def _one_line(match: re.Match[str]) -> str:
    body = match.group(0)[1:-1]
    return "[" + ", ".join(part.strip() for part in body.split(",") if part.strip()) + "]"


def _view(payload: object) -> ViewResult:
    fields = _object(payload, "views")
    pixels = _list(fields, "pixels")
    if len(pixels) != 2:
        raise RenderFailed(_problem("pixels", pixels, "two whole numbers"))
    side = [_whole(value, "pixels") for value in pixels]
    return ViewResult(
        name=_string(fields, "name"),
        file=Path(_string(fields, "file")),
        pixels=(side[0], side[1]),
        bytes=_integer(fields, "bytes"),
        ms=_integer(fields, "ms"),
        placeholders=_integer(fields, "placeholders"),
        downscales=_integer(fields, "downscales"),
    )


def _untextured(payload: object) -> UntexturedBlock:
    fields = _object(payload, "untextured")
    return UntexturedBlock(
        name=_string(fields, "block", "untextured"),
        textures=_strings(fields, "textures"),
    )


def _check_schema(fields: dict[str, object]) -> None:
    found = fields.get("schema")
    if isinstance(found, bool) or not isinstance(found, int) or found != JOB_SCHEMA:
        raise RenderFailed(
            f"the renderer answered with schema {found!r}, but this build of baumeister writes "
            f"and reads schema {JOB_SCHEMA}; the Node package and the engine are out of step"
        )


def _object(payload: object, where: str) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise RenderFailed(_problem(where, payload, "an object"))
    return cast(dict[str, object], payload)


def _string(fields: dict[str, object], key: str, where: str = "") -> str:
    value = fields.get(key)
    if not isinstance(value, str):
        raise RenderFailed(_problem(key, value, "a string", where))
    return value


def _integer(fields: dict[str, object], key: str, where: str = "") -> int:
    value = fields.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise RenderFailed(_problem(key, value, "a whole number", where))
    return value


def _whole(value: object, key: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RenderFailed(_problem(key, value, "a whole number"))
    return value


def _list(fields: dict[str, object], key: str) -> list[object]:
    value = fields.get(key)
    if not isinstance(value, list):
        raise RenderFailed(_problem(key, value, "a list"))
    return cast(list[object], value)


def _strings(fields: dict[str, object], key: str) -> tuple[str, ...]:
    values = _list(fields, key)
    for value in values:
        if not isinstance(value, str):
            raise RenderFailed(_problem(key, value, "a list of strings"))
    return tuple(cast(list[str], values))


def _problem(key: str, found: object, wanted: str, where: str = "") -> str:
    place = f" of {where}" if where else ""
    missing = "nothing" if found is None else repr(found)
    return (
        f"the renderer answered with {key}{place} {missing}, where {wanted} belongs; "
        f"the result on stdout is not the schema {JOB_SCHEMA} contract in renderer/src/job.ts"
    )
