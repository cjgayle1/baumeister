"""Filling one directory with the pictures a first look consists of.

The one place the default set, the runner and the sidecar meet, and the one place the retry
policy lives. It takes plain paths rather than a run directory, so the dependency runs one way:
`render` knows nothing about the run layout, and the `render` command in step 6 can point this at
an iteration it did not create.

Two verbs, one retry rule. `render_iteration` draws the default set into a fresh sidecar, which
is what `build` asks for; `render_again` draws named views and folds them into a sidecar that is
already there, which is what `baumeister render` asks for. They share the retry loop, the timing
and the writer, and neither learns what a run directory is.

The retry is one redraw of the whole set, triggered by a named view. Node's result is
all-or-nothing (`renderer/src/headless.ts` maps over the view list, so a throw takes the job with
it and no result arrives for the pictures already drawn), and merging a one-view retry into a
partial result would mean inventing a partial-result protocol and paying for a second atlas. The
measured cost of drawing the whole set again is about half a second of drawing on top of the
process start, against a one-in-thirty chance of throwing away a finished build.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

from baumeister.assets import AssetCache, default_cache
from baumeister.grid import Grid
from baumeister.render.errors import RenderError, RenderFailed
from baumeister.render.job import FailureKind, Job, JobResult, RenderFailure
from baumeister.render.runner import render_views
from baumeister.render.sidecar import (
    VIEWS_NAME,
    RenderRetry,
    ViewsSidecar,
    merged,
    read_views_json,
    write_views_json,
)
from baumeister.views import default_views

RETRY_KINDS: Final = (FailureKind.VIEW, FailureKind.RENDERER)
"""The two failures that look like a crash rather than a wrong input.

`job` and `assets` say the job file or the install is wrong, and a second attempt fails
identically and more slowly. `view` is what the measured flake arrives as: the renderer named
the picture it was drawing when it threw.
"""

RETRIES: Final = 1
"""One redraw per build.

A budget per view could mean eight redraws of eight views; one bounds the worst case at two
passes, which is what the measured fault needs: a single low-rate crash in the GL stack.
"""

MILLISECONDS: Final = 1000
JOIN: Final = " | "

THE_DEFAULT_SET: Final = "the default set"
THE_VIEWS_ASKED_FOR: Final = "the views asked for"
"""What the retry line says it is drawing again.

The redraw is the whole job either way (Node's result is all-or-nothing), and the job is the whole
default set for `build` and only the named views for `render`, so the line has to say which.
"""


def render_iteration(
    grid: Grid,
    renders: Path,
    *,
    sidecar_directory: Path | None = None,
    source: str | None = None,
    cache: AssetCache | None = None,
    report: Callable[[str], None] | None = None,
) -> ViewsSidecar:
    """Draw the default set into `renders`, write `views.json` into `sidecar_directory`, and say
    what it cost.

    Two directories rather than one, because D10 puts the pictures in `iter_01/renders/` and the
    sidecar one level up in `iter_01/`. `views.json` records each file relative to itself, so a
    run's sidecar says `renders/iso_045.png` and a flat output says `iso_045.png`, and both are
    right. `sidecar_directory` defaults to `renders` for the caller that wants them side by side.

    Raises RenderFailed when the renderer failed and there is no retry left, which is the caller's
    cue to remove the run (D15). A crash is retried once: `report` is told, in one line, that a
    view is being drawn again, and the retry is recorded in the sidecar.
    """
    beside = renders if sidecar_directory is None else sidecar_directory
    say = report if report is not None else _silence
    names = default_views(grid)
    started = time.monotonic()
    job, result, retries = _drawn(
        grid, names, renders, cache=cache, source=source, say=say, again=THE_DEFAULT_SET
    )
    wall_ms = round((time.monotonic() - started) * MILLISECONDS)
    sidecar = ViewsSidecar.of(grid, job, result, directory=beside, wall_ms=wall_ms, retries=retries)
    write_views_json(sidecar, beside)
    return sidecar


def render_again(
    grid: Grid,
    names: Sequence[str],
    renders: Path,
    *,
    sidecar_directory: Path | None = None,
    source: str | None = None,
    cache: AssetCache | None = None,
    report: Callable[[str], None] | None = None,
) -> ViewsSidecar:
    """Draw these views into `renders`, merge them into the views.json beside them, write it back.

    The sidecar is read first, so a directory nobody has rendered into is refused before a picture
    is drawn: writing a fresh one would mean deriving the build's own facts here and presenting
    them as if a build had measured them, which is the failure this whole verb exists to avoid.

    Raises SidecarInvalid when there is no views.json to merge into or it cannot be read,
    RenderError when the sidecar was written against a different drop, UnknownView on a name
    outside D8, and RenderFailed on a flat name, a name asked for twice, or a renderer that failed
    with no retry left.
    """
    beside = renders if sidecar_directory is None else sidecar_directory
    say = report if report is not None else _silence
    existing = read_views_json(beside / VIEWS_NAME)
    _one_drop(existing, cache if cache is not None else default_cache())
    started = time.monotonic()
    job, result, retries = _drawn(
        grid, names, renders, cache=cache, source=source, say=say, again=THE_VIEWS_ASKED_FOR
    )
    wall_ms = round((time.monotonic() - started) * MILLISECONDS)
    drawn = ViewsSidecar.of(grid, job, result, directory=beside, wall_ms=wall_ms, retries=retries)
    sidecar = merged(existing, drawn, grid)
    write_views_json(sidecar, beside)
    return sidecar


def _one_drop(existing: ViewsSidecar, cache: AssetCache) -> None:
    """One drop inside one iteration (ADR-015).

    `views.json` carries a single `drop` for every picture beside it. Drawing one of them against
    another drop's assets would make that field a lie about half the directory, and the pictures
    would not compare.
    """
    if existing.drop != cache.drop:
        raise RenderError(
            f"the pictures in this iteration were drawn against drop {existing.drop} and this "
            f"render would draw against {cache.drop}, so {VIEWS_NAME} could name only one of "
            f"them; build again rather than mixing two drops in one iteration"
        )


def _drawn(
    grid: Grid,
    names: Sequence[str],
    renders: Path,
    *,
    cache: AssetCache | None,
    source: str | None,
    say: Callable[[str], None],
    again: str,
) -> tuple[Job, JobResult, tuple[RenderRetry, ...]]:
    retries: list[RenderRetry] = []
    while True:
        try:
            job, result = render_views(grid, names, renders, cache=cache, source=source)
        except RenderFailed as failed:
            failure = failed.failure
            if len(retries) >= RETRIES or failure is None or failure.kind not in RETRY_KINDS:
                raise
            retries.append(RenderRetry.of(failure))
            say(_drawing_it_again(failure, again))
            continue
        return job, result, tuple(retries)


def _drawing_it_again(failure: RenderFailure, again: str) -> str:
    """The one line the caller prints when a picture is redrawn.

    Loud on purpose: a flake absorbed in silence is a flake nobody measures. One line, because
    the renderer's own message may carry a stack and this is a warning, not a report.
    """
    drawing = failure.view if failure.view is not None else "the set"
    frame = failure.frame()
    broke = f"; it broke at {frame}" if frame is not None else ""
    return (
        f"the renderer crashed on {drawing} ({failure.kind}): {_one_line(failure.message)}"
        f"{broke}; drawing {again} again once"
    )


def _one_line(text: str) -> str:
    return JOIN.join(stripped for line in text.splitlines() if (stripped := line.strip()))


def _silence(message: str) -> None:
    return None
