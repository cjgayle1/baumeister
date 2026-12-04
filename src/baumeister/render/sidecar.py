"""`views.json`: what the pictures beside it show, in one file per iteration (D12).

Everything in here is a fact the caller already has. The build gives the dimensions, the block
count, the material histogram and the level report; the job gives each view's camera, clip and
cell count; the result gives the files, the sizes, the times and the list of blocks that could
not be drawn. Nothing is measured again and nothing is asked of Node twice.

Two of the shapes are decisions. `file` is written relative to the directory the sidecar sits in,
because Node reports absolute paths (it writes the files) and a run directory that is moved or
archived would otherwise carry dead paths. And `render` reports the atlas apart from the views,
because a slow job is either a slow atlas or slow drawing and the gate has to know which.

`unrendered` counts each undrawable block name in the build's own grid rather than per view. A
chest is one chest however many pictures it appears in; counting per view would report eight
chests for one chest in an eight-view set. `untextured` is the same list for the other half of
the fidelity gap (D17): a block whose model drew but whose sprites missed the atlas, so it wears
the missing-texture checker on correct geometry. The two are kept apart because the repairs are
different, and a name is never on both.

`render` carries three facts beyond D12's wording and the schema number stays 1, by the rule
`run.py` states for the manifest: a field added with a safe default does not bump a schema.
`wall_ms` is what the render cost the engine rather than what Node measured of itself, `retries`
names every view that had to be drawn twice, so a low-rate crash is discoverable in the artifact
instead of only in whatever terminal happened to be open, and `drawn` names the views this block's
numbers belong to.

The whole block is the record of ONE renderer call, never of an iteration's history (D18), so its
fields order as `views_ms <= total_ms <= wall_ms`, up to the rounding note `merged` carries.
`merged` is where that rule earns its keep and where the reasoning for it is written down.

`read_views_json` and `merged` are the other direction, which is what `baumeister render` needs:
one picture is drawn again and its record replaces the one that was there, while every fact the
build measured stays exactly as the build wrote it. The reader is strict in the shape
`run.read_manifest` is strict, because a run directory is archival and a reader that guesses at a
field it does not recognise only hides the drift. `camera` and `clip` are not read at all: they
are re-derived from the view's name, which is already how `_record` writes them, so the name stays
the single source of truth for what a picture is a picture of.
"""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from baumeister.grid import Grid
from baumeister.render.errors import RenderFailed, SidecarInvalid
from baumeister.render.job import (
    ENCODING,
    INDENT,
    FailureKind,
    Job,
    JobResult,
    RenderFailure,
    ViewResult,
)
from baumeister.views import (
    BuildSpace,
    Camera,
    Clip,
    Level,
    LevelReport,
    TexturedView,
    UnknownView,
    clipped,
    detect_levels,
    materials,
    parse_view,
    top_materials,
)

VIEWS_SCHEMA: Final = 1
VIEWS_NAME: Final = "views.json"


@dataclass(frozen=True)
class ViewRecord:
    """What D12 records about one picture."""

    file: str
    """Relative to the directory views.json sits in."""

    camera: Camera
    clip: Clip | None
    pixels: tuple[int, int]
    bytes: int
    ms: int
    cells: int
    """D12's "cells visible": how many blocks this view's clipped grid holds."""

    def as_dict(self) -> dict[str, object]:
        return {
            "file": self.file,
            "camera": {
                "kind": str(self.camera.kind),
                "azimuth": self.camera.azimuth,
                "elevation": self.camera.elevation,
            },
            "clip": None
            if self.clip is None
            else {
                "axis": str(self.clip.axis),
                "coordinate": self.clip.coordinate,
                "side": None if self.clip.side is None else str(self.clip.side),
            },
            "pixels": list(self.pixels),
            "bytes": self.bytes,
            "ms": self.ms,
            "cells": self.cells,
        }


@dataclass(frozen=True)
class RenderRetry:
    """One view the renderer crashed on and was asked to draw again.

    Kept in views.json so a one-in-thirty fault is discoverable in the artifact rather than only
    in whatever terminal happened to be open. `frame` is the first stack frame the renderer
    named, which is what says whether two flakes are the same flake.
    """

    view: str | None
    kind: FailureKind
    message: str
    frame: str | None

    @classmethod
    def of(cls, failure: RenderFailure) -> RenderRetry:
        return cls(
            view=failure.view,
            kind=failure.kind,
            message=failure.message,
            frame=failure.frame(),
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "view": self.view,
            "kind": str(self.kind),
            "message": self.message,
            "frame": self.frame,
        }


@dataclass(frozen=True)
class Untextured:
    """One block that drew with the wrong skin, and how many of it the build holds.

    Beside `unrendered` rather than folded into it (D17). A name here drew the right geometry
    wearing the atlas's magenta and black checker; a name there drew nothing and got a solid
    magenta cube. They are different repairs, so they are different lists, and no name is on both.
    """

    name: str
    count: int
    textures: tuple[str, ...]
    """The sprite ids that missed the atlas, which is what says why.

    `minecraft:entity/bed/red` tells a reader the P2 asset cache does not extract entity textures
    (D9) rather than that a bed is somehow broken, and it is the input a P3 ruling on stand-in
    models needs.
    """

    def as_dict(self) -> dict[str, object]:
        return {"name": self.name, "count": self.count, "textures": list(self.textures)}


@dataclass(frozen=True)
class ViewsSidecar:
    """D12's views.json, schema 1: one file per iteration."""

    schema: int
    drop: str
    renderer: str
    deepslate: str
    dimensions: tuple[int, int, int]
    blocks: int
    materials: Mapping[str, int]
    levels: LevelReport
    unrendered: tuple[tuple[str, int], ...]
    untextured: tuple[Untextured, ...]
    atlas_ms: int
    views_ms: int
    total_ms: int
    views: Mapping[str, ViewRecord]
    wall_ms: int | None = None
    """What the render cost the engine, process start and any retry included.

    Node's own `total_ms` cannot see the seconds spent starting npm, `xvfb-run` and node, so this
    is the honest answer to D15's "records the render time". None when nobody measured it.
    """

    retries: tuple[RenderRetry, ...] = ()
    """Every view that had to be drawn twice. Empty on a clean run."""

    drawn: tuple[str, ...] = ()
    """The views the call this `render` block describes actually drew, in job order.

    Without it "these numbers are the last call's" is true but uncheckable from the file: `views`
    lists records from several calls and nothing says which of them the timings belong to.
    """

    @classmethod
    def of(
        cls,
        grid: Grid,
        job: Job,
        result: JobResult,
        *,
        directory: Path,
        wall_ms: int | None = None,
        retries: tuple[RenderRetry, ...] = (),
    ) -> ViewsSidecar:
        """Every fact D12 asks for, from the build and from what came back."""
        counts = materials(grid)
        cells = {view.name: len(view.blocks) for view in job.views}
        return cls(
            schema=VIEWS_SCHEMA,
            drop=result.drop,
            renderer=result.renderer,
            deepslate=result.deepslate,
            dimensions=BuildSpace.of(grid).bounds.size,
            blocks=len(grid),
            materials=counts,
            levels=detect_levels(grid),
            unrendered=tuple((name, counts.get(name, 0)) for name in result.unrendered),
            untextured=tuple(
                Untextured(name=row.name, count=counts.get(row.name, 0), textures=row.textures)
                for row in result.untextured
            ),
            atlas_ms=result.atlas_ms,
            views_ms=sum(view.ms for view in result.views),
            total_ms=result.ms,
            views={
                view.name: _record(view, cells.get(view.name, 0), directory)
                for view in result.views
            },
            wall_ms=wall_ms,
            retries=retries,
            drawn=tuple(view.name for view in result.views),
        )

    def as_dict(self) -> dict[str, object]:
        width, height, length = self.dimensions
        return {
            "schema": self.schema,
            "drop": self.drop,
            "renderer": self.renderer,
            "deepslate": self.deepslate,
            "dimensions": {"width": width, "height": height, "length": length},
            "blocks": self.blocks,
            "materials": dict(self.materials),
            "top_materials": [
                {"name": name, "count": count} for name, count in top_materials(self.materials)
            ],
            "levels": {
                "threshold": self.levels.threshold,
                "derived": self.levels.derived,
                "signal": list(self.levels.signal),
                "levels": [
                    {
                        "floor_y": level.floor_y,
                        "plan_y": level.plan_y,
                        "cut_y": level.cut_y,
                        "standing": level.standing,
                    }
                    for level in self.levels.levels
                ],
            },
            "unrendered": [{"name": name, "count": count} for name, count in self.unrendered],
            "untextured": [row.as_dict() for row in self.untextured],
            "render": {
                "atlas_ms": self.atlas_ms,
                "views_ms": self.views_ms,
                "total_ms": self.total_ms,
                "wall_ms": self.wall_ms,
                "retries": [retry.as_dict() for retry in self.retries],
                "drawn": list(self.drawn),
            },
            "views": {name: record.as_dict() for name, record in self.views.items()},
        }


def write_views_json(sidecar: ViewsSidecar, directory: Path) -> Path:
    """Writes views.json into directory, in the shape `run.py` already writes a manifest in."""
    path = directory / VIEWS_NAME
    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(sidecar.as_dict(), indent=INDENT, ensure_ascii=False) + "\n", encoding=ENCODING
    )
    return path


def read_views_json(path: Path) -> ViewsSidecar:
    """The inverse of `write_views_json`. Raises SidecarInvalid naming the file and the field.

    `top_materials` is not read: it is a total order over `materials` (`views/stats.py`), so
    `as_dict` derives it again on the way out and the round trip is byte-stable either way.
    """
    payload = _payload(path)
    _check_schema(payload, path)
    render = _object(payload, "render", path)
    return ViewsSidecar(
        schema=VIEWS_SCHEMA,
        drop=_string(payload, "drop", path),
        renderer=_string(payload, "renderer", path),
        deepslate=_string(payload, "deepslate", path),
        dimensions=_dimensions(payload, path),
        blocks=_integer(payload, "blocks", path),
        materials=_materials(payload, path),
        levels=_levels(payload, path),
        unrendered=_unrendered(payload, path),
        untextured=_untextured(payload, path),
        atlas_ms=_integer(render, "atlas_ms", path, "render"),
        views_ms=_integer(render, "views_ms", path, "render"),
        total_ms=_integer(render, "total_ms", path, "render"),
        views=_views(payload, path),
        wall_ms=_optional_integer(render, "wall_ms", path, "render"),
        retries=_retries(render, path),
        drawn=_drawn(render, path),
    )


def merged(existing: ViewsSidecar, drawn: ViewsSidecar, grid: Grid) -> ViewsSidecar:
    """`existing` with the views `drawn` holds replaced, and the build's own facts untouched.

    Kept from `existing`: dimensions, blocks, materials, levels. This call drew pictures, it did
    not rebuild, and recomputing those would let a redraw quietly restate what the build measured.
    `unrendered` and `untextured` are both recomputed by one rule: what `drawn` named, plus what a
    view that was not redrawn still shows.

    The whole `render` block is `drawn`'s (D18). It is the record of ONE renderer call, never of
    an iteration's history, so `atlas_ms`, `views_ms`, `total_ms`, `wall_ms`, `retries` and the
    `drawn` list all describe the process that just ran and nothing in the block is derived from
    the merged `views` map. That is what D15 asks the block to be, it is what three of the four
    numbers already were, and it is the only rule under which they order at all:

        views_ms <= total_ms <= wall_ms

    `views_ms` used to be the sum over every view in the merged file while the other three were
    replaced, which put a part inside a smaller whole (`views_ms 613` against `total_ms 213` after
    a two-view redraw of seven) and left no way to tell which field described what. Cumulative was
    rejected rather than fixed: a view redrawn twice contributes one `ms` to a cumulative
    `views_ms` while `total_ms` has accumulated both calls, so the cumulative rule is not even
    self-consistent, and D15 wants the cost of a render rather than the lifetime cost of a
    directory.

    The tighter `atlas_ms + views_ms <= total_ms` is true of the durations and only nearly true of
    the numbers. Node starts its clock before the atlas and stops it after the last view
    (`renderer/src/headless.ts`), so the real durations nest, but every field rounds its own
    duration on its own, and that costs up to half a millisecond a term however long the render
    ran. Measured: a seven-view hut redrawn two views came back `atlas_ms 17, views_ms 188,
    total_ms 204`, over by one. The weaker rule rides the same roundings: `views_ms` is one
    rounding per drawn view against one rounding of the whole call, so it stays under while the
    atlas and the gaps between views keep more than half a millisecond of slack per view drawn,
    which every real render does; only a call redrawing very many small views can round a
    millisecond or two past it. Nothing is enforced at write time either way: refusing to write a
    sidecar over a rounding artefact would throw away a finished build.
    """
    views = dict(existing.views)
    views.update(drawn.views)
    showing = _showing(grid, views, drawn.views)
    return ViewsSidecar(
        schema=VIEWS_SCHEMA,
        drop=drawn.drop,
        renderer=drawn.renderer,
        deepslate=drawn.deepslate,
        dimensions=existing.dimensions,
        blocks=existing.blocks,
        materials=existing.materials,
        levels=existing.levels,
        unrendered=_still_named(
            {name: (name, count) for name, count in existing.unrendered},
            {name: (name, count) for name, count in drawn.unrendered},
            showing,
        ),
        untextured=_still_named(
            {row.name: row for row in existing.untextured},
            {row.name: row for row in drawn.untextured},
            showing,
        ),
        atlas_ms=drawn.atlas_ms,
        views_ms=drawn.views_ms,
        total_ms=drawn.total_ms,
        views=views,
        wall_ms=drawn.wall_ms,
        retries=drawn.retries,
        drawn=drawn.drawn,
    )


def _showing(
    grid: Grid, views: Mapping[str, ViewRecord], redrawn: Mapping[str, ViewRecord]
) -> frozenset[str]:
    """Every block name some view that was not redrawn still shows."""
    return frozenset(
        name
        for view in views
        if view not in redrawn
        for name in materials(clipped(grid, parse_view(view)))
    )


def _still_named[Row](
    existing: Mapping[str, Row], named: Mapping[str, Row], showing: frozenset[str]
) -> tuple[Row, ...]:
    """`unrendered` or `untextured` after a partial redraw, by one rule for both.

    `Row` is whatever the list holds beside its block name: `unrendered`'s `(name, count)` pair,
    or an `Untextured`.

    A block name belongs in the list when this call named it, or when some view that was not
    redrawn still shows it and the existing file listed it. That is the whole rule: a view
    contributes its own entries and the ones it used to contribute go away.

    It is sound because both sets are knowable from the job. The default set always holds at least
    one unclipped view (`iso_045`, `top`), so the lists `build` wrote cover the whole build, and a
    name that neither this call nor any surviving view can show is a name whose only picture was
    just replaced.

    The order is the existing file's for the names that survive, then the new names in the order
    the renderer named them, so a redraw that changes nothing leaves the list byte-identical. A
    surviving name keeps the row the existing file recorded; a name this call named takes this
    call's, which is what carries a fresh count and a fresh sprite list.

    One helper serves both because both are keyed by block name and both carry the same
    count-in-the-build rule. A second copy of this reasoning would be a second place to get the
    survivor rule wrong.
    """
    order = [name for name in existing if name in named or name in showing]
    order += [name for name in named if name not in existing]
    return tuple(named[name] if name in named else existing[name] for name in order)


def _payload(path: Path) -> dict[str, object]:
    try:
        raw = path.read_text(encoding=ENCODING)
    except OSError as error:
        raise SidecarInvalid(f"the sidecar {path} cannot be read ({error})") from error
    try:
        parsed = json.loads(raw)
    except ValueError as error:
        raise SidecarInvalid(f"the sidecar {path} is not readable JSON ({error})") from error
    if not isinstance(parsed, dict):
        raise SidecarInvalid(f"the sidecar {path} holds a {type(parsed).__name__}, not an object")
    return cast(dict[str, object], parsed)


def _check_schema(payload: dict[str, object], path: Path) -> None:
    found = payload.get("schema")
    if isinstance(found, bool) or not isinstance(found, int) or found != VIEWS_SCHEMA:
        raise SidecarInvalid(
            f"the sidecar {path} carries schema {found!r}, but this build of baumeister reads "
            f"schema {VIEWS_SCHEMA}"
        )


def _dimensions(payload: dict[str, object], path: Path) -> tuple[int, int, int]:
    fields = _object(payload, "dimensions", path)
    return (
        _integer(fields, "width", path, "dimensions"),
        _integer(fields, "height", path, "dimensions"),
        _integer(fields, "length", path, "dimensions"),
    )


def _materials(payload: dict[str, object], path: Path) -> dict[str, int]:
    fields = _object(payload, "materials", path)
    return {name: _integer(fields, name, path, "materials") for name in fields}


def _levels(payload: dict[str, object], path: Path) -> LevelReport:
    fields = _object(payload, "levels", path)
    return LevelReport(
        levels=tuple(_level(row, path) for row in _list(fields, "levels", path, "levels")),
        signal=tuple(
            _whole(value, "signal", path, "levels")
            for value in _list(fields, "signal", path, "levels")
        ),
        threshold=_integer(fields, "threshold", path, "levels"),
        derived=_flag(fields, "derived", path, "levels"),
    )


def _level(row: object, path: Path) -> Level:
    fields = _row(row, "levels", path)
    return Level(
        floor_y=_integer(fields, "floor_y", path, "levels"),
        plan_y=_integer(fields, "plan_y", path, "levels"),
        cut_y=_integer(fields, "cut_y", path, "levels"),
        standing=_integer(fields, "standing", path, "levels"),
    )


def _unrendered(payload: dict[str, object], path: Path) -> tuple[tuple[str, int], ...]:
    rows = _list(payload, "unrendered", path)
    return tuple(_undrawable(row, path) for row in rows)


def _undrawable(row: object, path: Path) -> tuple[str, int]:
    fields = _row(row, "unrendered", path)
    return (
        _string(fields, "name", path, "unrendered"),
        _integer(fields, "count", path, "unrendered"),
    )


def _untextured(payload: dict[str, object], path: Path) -> tuple[Untextured, ...]:
    rows = _list(payload, "untextured", path)
    return tuple(_wrong_skin(row, path) for row in rows)


def _wrong_skin(row: object, path: Path) -> Untextured:
    fields = _row(row, "untextured", path)
    return Untextured(
        name=_string(fields, "name", path, "untextured"),
        count=_integer(fields, "count", path, "untextured"),
        textures=_sprites(fields, path),
    )


def _sprites(fields: dict[str, object], path: Path) -> tuple[str, ...]:
    values = _list(fields, "textures", path, "untextured")
    for value in values:
        if not isinstance(value, str):
            raise SidecarInvalid(
                _problem(path, "textures", value, "a list of strings", "untextured")
            )
    return tuple(cast(list[str], values))


def _drawn(render: dict[str, object], path: Path) -> tuple[str, ...]:
    values = _list(render, "drawn", path, "render")
    for value in values:
        if not isinstance(value, str):
            raise SidecarInvalid(_problem(path, "drawn", value, "a list of strings", "render"))
    return tuple(cast(list[str], values))


def _retries(render: dict[str, object], path: Path) -> tuple[RenderRetry, ...]:
    rows = _list(render, "retries", path, "render")
    return tuple(_retry(row, path) for row in rows)


def _retry(row: object, path: Path) -> RenderRetry:
    fields = _row(row, "render.retries", path)
    return RenderRetry(
        view=_optional_string(fields, "view", path, "render.retries"),
        kind=_kind(fields, path),
        message=_string(fields, "message", path, "render.retries"),
        frame=_optional_string(fields, "frame", path, "render.retries"),
    )


def _kind(fields: dict[str, object], path: Path) -> FailureKind:
    found = fields.get("kind")
    try:
        return FailureKind(found)
    except ValueError as error:
        kinds = ", ".join(FailureKind)
        raise SidecarInvalid(
            f"the sidecar {path} carries kind {found!r} of render.retries, where one of {kinds} "
            f"belongs"
        ) from error


def _views(payload: dict[str, object], path: Path) -> dict[str, ViewRecord]:
    fields = _object(payload, "views", path)
    return {name: _read_record(name, fields[name], path) for name in fields}


def _read_record(name: str, row: object, path: Path) -> ViewRecord:
    fields = _row(row, f"views.{name}", path)
    drawn = _textured(name, path)
    pixels = _list(fields, "pixels", path, f"views.{name}")
    if len(pixels) != 2:
        raise SidecarInvalid(_problem(path, "pixels", pixels, "two whole numbers", f"views.{name}"))
    return ViewRecord(
        file=_string(fields, "file", path, f"views.{name}"),
        camera=drawn.camera,
        clip=drawn.clip,
        pixels=(
            _whole(pixels[0], "pixels", path, f"views.{name}"),
            _whole(pixels[1], "pixels", path, f"views.{name}"),
        ),
        bytes=_integer(fields, "bytes", path, f"views.{name}"),
        ms=_integer(fields, "ms", path, f"views.{name}"),
        cells=_integer(fields, "cells", path, f"views.{name}"),
    )


def _textured(name: str, path: Path) -> TexturedView:
    """The view a sidecar key names, refusing anything a `ViewRecord` cannot hold.

    A flat name is refused rather than tolerated: a `ViewRecord` has a camera and a clip, a flat
    drawing has neither, and `build` writes no flat picture into a run.
    """
    try:
        view = parse_view(name)
    except UnknownView as unknown:
        raise SidecarInvalid(
            f"the sidecar {path} keys a view on {name!r}, which the D8 grammar does not know "
            f"({unknown})"
        ) from unknown
    if not isinstance(view, TexturedView):
        raise SidecarInvalid(
            f"the sidecar {path} keys a view on {name!r}, which is a flat view Python draws "
            f"itself; views.json records the textured names iso_NNN, top, cut_yNN and "
            f"sec_<axis>NN_<side>"
        )
    return view


def _object(payload: dict[str, object], key: str, path: Path, where: str = "") -> dict[str, object]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise SidecarInvalid(_problem(path, key, value, "an object", where))
    return cast(dict[str, object], value)


def _row(row: object, where: str, path: Path) -> dict[str, object]:
    if not isinstance(row, dict):
        raise SidecarInvalid(_problem(path, where, row, "an object"))
    return cast(dict[str, object], row)


def _list(payload: dict[str, object], key: str, path: Path, where: str = "") -> list[object]:
    value = payload.get(key)
    if not isinstance(value, list):
        raise SidecarInvalid(_problem(path, key, value, "a list", where))
    return cast(list[object], value)


def _string(payload: dict[str, object], key: str, path: Path, where: str = "") -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise SidecarInvalid(_problem(path, key, value, "a string", where))
    return value


def _optional_string(
    payload: dict[str, object], key: str, path: Path, where: str = ""
) -> str | None:
    value = payload.get(key)
    if value is None or isinstance(value, str):
        return value
    raise SidecarInvalid(_problem(path, key, value, "a string or null", where))


def _integer(payload: dict[str, object], key: str, path: Path, where: str = "") -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise SidecarInvalid(_problem(path, key, value, "a whole number", where))
    return value


def _flag(payload: dict[str, object], key: str, path: Path, where: str = "") -> bool:
    """A boolean with a safe default, so a file written before the field existed still reads."""
    value = payload.get(key, False)
    if isinstance(value, bool):
        return value
    raise SidecarInvalid(_problem(path, key, value, "true or false", where))


def _optional_integer(
    payload: dict[str, object], key: str, path: Path, where: str = ""
) -> int | None:
    value = payload.get(key)
    if value is None or (isinstance(value, int) and not isinstance(value, bool)):
        return value
    raise SidecarInvalid(_problem(path, key, value, "a whole number or null", where))


def _whole(value: object, key: str, path: Path, where: str = "") -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SidecarInvalid(_problem(path, key, value, "a whole number", where))
    return value


def _problem(path: Path, key: str, found: object, wanted: str, where: str = "") -> str:
    place = f" of {where}" if where else ""
    missing = "nothing" if found is None else repr(found)
    return f"the sidecar {path} carries {key}{place} {missing}, where {wanted} belongs"


def _record(view: ViewResult, cells: int, directory: Path) -> ViewRecord:
    drawn = parse_view(view.name)
    if not isinstance(drawn, TexturedView):
        raise RenderFailed(
            f"the renderer answered with a view named {view.name!r}, which is a flat view Python "
            f"draws itself; nothing in the job asked Node for it"
        )
    return ViewRecord(
        file=_relative(view.file, directory),
        camera=drawn.camera,
        clip=drawn.clip,
        pixels=view.pixels,
        bytes=view.bytes,
        ms=view.ms,
        cells=cells,
    )


def _relative(file: Path, directory: Path) -> str:
    return os.path.relpath(file, directory).replace(os.sep, "/")
