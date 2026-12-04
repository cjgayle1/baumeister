"""Finding the Node package, running it once, and reading what it said.

This is the only place in the engine that starts a subprocess for a picture, and it starts one
per call however many views are asked for. That is D11's whole point: the texture atlas is built
once and amortised over the list, so eight views of a build cost one atlas and eight draws rather
than eight of each.

The renderer is invoked through its own npm script rather than through `node` directly, because
the `xvfb-run` wrapper lives in `renderer/package.json`. Platform knowledge stays in the Node
package and Python never learns what an X display is.

The job file is written into the output directory and left there. It is the exact input that
produced the pictures, it is tens of kilobytes, and it is what makes a render reproducible by
hand: `npm run render -- <that file>` draws them again.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from baumeister.assets import AssetCache, default_cache
from baumeister.grid import Grid
from baumeister.render.errors import RendererMissing, RenderFailed
from baumeister.render.job import (
    ENCODING,
    JOB_SCHEMA,
    ImageBudget,
    Job,
    JobResult,
    RenderFailure,
    as_json,
    job_view,
)
from baumeister.views import BuildSpace, FlatView, TexturedView, parse_view

RENDERER_ENV: Final = "BAUMEISTER_RENDERER"
RENDERER_DIR: Final = "renderer"
PACKAGE_NAME: Final = "package.json"
RENDER_SCRIPT: Final = ("npm", "run", "--silent", "render", "--")
TIMEOUT_SECONDS: Final = 300
KILL_GRACE_SECONDS: Final = 5
"""How long the group gets to go down politely.

TERM first, because `xvfb-run` removes its display lock on the way out and a machine that times
out repeatedly would otherwise collect stale locks; KILL after, because a wedged GL stack is
exactly the case where politeness is not answered.
"""
JOB_NAME: Final = "job.json"
ASSETS_PATH: Final = ("assets", "minecraft")

NOTHING: Final = "(nothing)"
JOIN: Final = " | "
NOISE_LIMIT: Final = 400
"""Roughly three stack frames, which is as much echo as a message needs once the reason is in it."""

SCHEMA_KEY: Final = "schema"
OBJECT_START: Final = "{"
ELLIPSIS: Final = " ..."


@dataclass(frozen=True)
class Spoken:
    """Everything the renderer printed on stdout, split into the answer and the rest.

    stdout is a stream of lines, not a document. On an Actions runner the `xvfb-run` build folds
    the child's stderr into its stdout, so a refusal arrives as the JSON object followed by the
    human-readable stack, with stderr empty; measured 2026-09-18 on ubuntu-latest, xvfb
    2:21.1.12-1ubuntu1.6, where this box's 2:21.1.22-1ubuntu1 keeps them apart. Reading the last
    line reads a stack frame.

    `answer` is the first line that is a JSON object carrying `schema`, which is the one key
    `JobResult` and `JobFailure` both have in `renderer/src/job.ts`, so one rule finds either. Its
    value is not checked here: a schema the engine does not read must still reach `JobResult.of`,
    which says that the Node package and the engine are out of step.
    """

    answer: dict[str, object] | None
    noise: str
    """Every other line, in the order it arrived, newline joined."""

    @classmethod
    def of(cls, stdout: str) -> Spoken:
        answer: dict[str, object] | None = None
        rest: list[str] = []
        for line in stdout.splitlines():
            if answer is None:
                spoken = _answer(line)
                if spoken is not None:
                    answer = spoken
                    continue
            rest.append(line)
        return cls(answer=answer, noise="\n".join(rest))


def _answer(text: str) -> dict[str, object] | None:
    """This one line read as the renderer's answer, or None.

    The `{` test is not decoration: a merged stack can be hundreds of lines and none of them are
    worth handing to a JSON parser.
    """
    stripped = text.strip()
    if not stripped.startswith(OBJECT_START):
        return None
    try:
        payload = json.loads(stripped)
    except ValueError:
        return None
    if not isinstance(payload, dict):
        return None
    fields = cast(dict[str, object], payload)
    return fields if SCHEMA_KEY in fields else None


def _quoted(text: str, limit: int | None = None) -> str:
    """Any number of lines as one, capped when asked, or NOTHING when there were none.

    `BaumeisterError` promises the CLI turns a message into one line on stderr, and both channels
    can now hold a stack, so every channel that reaches a message comes through here.
    """
    lines = [stripped for stripped in (line.strip() for line in text.splitlines()) if stripped]
    if not lines:
        return NOTHING
    joined = JOIN.join(lines)
    if limit is not None and len(joined) > limit:
        return joined[:limit] + ELLIPSIS
    return joined


def renderer_root() -> Path:
    """BAUMEISTER_RENDERER, else `renderer/` beside the installed package (D6).

    The same shape as `BAUMEISTER_CACHE_DIR` in `assets/cache.py`: one environment variable, then
    the repository layout. P2 runs from a checkout; end-user installation is a P4 question.
    """
    override = os.environ.get(RENDERER_ENV)
    root = Path(override).expanduser() if override else _beside_package()
    if not (root / PACKAGE_NAME).is_file():
        raise RendererMissing(
            f"no {PACKAGE_NAME} under {root}, so there is no renderer to run; point "
            f"{RENDERER_ENV} at the Node package, or run `npm ci` in {RENDERER_DIR}/ from a "
            f"repository checkout"
        )
    return root


def render_views(
    grid: Grid,
    names: Sequence[str],
    out_dir: Path,
    *,
    cache: AssetCache | None = None,
    source: str | None = None,
) -> tuple[Job, JobResult]:
    """Write one job for these view names, render it in one process, read the result.

    Raises UnknownView on a name outside D8's grammar, RendererMissing when the Node package is
    not there, and RenderFailed when it ran and did not come back with a result. A name that
    parses to a flat view is refused here rather than drawn: `diagram_png` is the other medium,
    and a caller that mixes the two wants to know which half it is talking to. A name asked twice
    is refused too, because one view is one picture.
    """
    job = write_job(grid, names, out_dir, cache=cache, source=source)
    return job, run_job(out_dir / JOB_NAME)


def write_job(
    grid: Grid,
    names: Sequence[str],
    out_dir: Path,
    *,
    cache: AssetCache | None = None,
    source: str | None = None,
) -> Job:
    """The job these names make of this build, written into out_dir as JOB_NAME."""
    space = BuildSpace.of(grid)
    assets = cache if cache is not None else default_cache()
    job = Job(
        schema=JOB_SCHEMA,
        assets_root=str(assets.root.joinpath(*ASSETS_PATH)),
        drop=assets.drop,
        out_dir=str(out_dir.resolve()),
        source=source,
        image=ImageBudget.of(space.bounds.size),
        views=tuple(job_view(grid, view, space) for view in _textured(names)),
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / JOB_NAME).write_text(as_json(job.as_dict()), encoding=ENCODING)
    return job


def run_job(path: Path) -> JobResult:
    """Run the renderer over one job file and read the one JSON line it printed on stdout.

    The order the three outcomes are decided in: a reason the renderer named beats an exit code,
    and an exit code beats a result that never arrived.
    """
    finished = _finished(path)
    spoken = Spoken.of(finished.stdout)
    failure = RenderFailure.of(spoken.answer)
    if failure is not None:
        raise RenderFailed(_why_it_refused(path, failure, spoken), failure)
    if finished.returncode != 0:
        raise RenderFailed(_what_went_wrong(path, finished, spoken))
    if spoken.answer is None:
        raise RenderFailed(_said_nothing_readable(path, finished, spoken))
    return JobResult.of(spoken.answer)


def _finished(path: Path) -> subprocess.CompletedProcess[str]:
    """Run the renderer once and collect both channels.

    `start_new_session` puts npm, the `xvfb-run` it spawns and the `node` underneath it in one
    process group of their own, so a timeout can take the whole tree. `subprocess.run` kills only
    the process it started, which left an orphaned X server and renderer behind on every timeout.
    """
    root = renderer_root()
    command = [*RENDER_SCRIPT, str(path.resolve())]
    try:
        started = subprocess.Popen(
            command,
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            start_new_session=True,
        )
    except FileNotFoundError as missing:
        raise RendererMissing(
            f"{RENDER_SCRIPT[0]} is not on PATH, so the renderer in {root} cannot be started "
            f"({missing}); install the Node version in {RENDERER_DIR}/.nvmrc"
        ) from missing
    with started:
        try:
            stdout, stderr = started.communicate(timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired as slow:
            _take_the_group_down(started)
            raise RenderFailed(
                f"the renderer did not finish {path} inside {TIMEOUT_SECONDS} seconds, so its "
                f"whole process group was killed ({slow})"
            ) from slow
    return subprocess.CompletedProcess(command, started.returncode, stdout, stderr)


def _take_the_group_down(started: subprocess.Popen[str]) -> None:
    """TERM the group, wait KILL_GRACE_SECONDS, then KILL whatever is still standing.

    `communicate` rather than `wait` at each step, because the pipes are still open and a
    grandchild with a full buffer would never reach its own signal handler.
    """
    _signal_group(started, signal.SIGTERM)
    try:
        started.communicate(timeout=KILL_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        _signal_group(started, signal.SIGKILL)
        started.communicate()


def _signal_group(started: subprocess.Popen[str], which: signal.Signals) -> None:
    try:
        os.killpg(os.getpgid(started.pid), which)
    except ProcessLookupError:
        return


def _beside_package() -> Path:
    """`renderer/` at the root of the checkout `src/baumeister/` lives in."""
    return Path(__file__).resolve().parents[3] / RENDERER_DIR


def _textured(names: Sequence[str]) -> list[TexturedView]:
    views: list[TexturedView] = []
    seen: set[str] = set()
    for name in names:
        view = parse_view(name)
        if isinstance(view, FlatView):
            raise RenderFailed(
                f"{name!r} is a flat view, which Python draws itself through `diagram_png`; the "
                f"renderer draws the textured names iso_NNN, top, cut_yNN and sec_<axis>NN_<side>"
            )
        if view.name in seen:
            raise RenderFailed(
                f"{name!r} is asked for twice, and one view is one picture: the renderer would "
                f"draw it twice into one file and views.json would hold it once"
            )
        seen.add(view.name)
        views.append(view)
    return views


def _why_it_refused(path: Path, failure: RenderFailure, spoken: Spoken) -> str:
    """The reason the renderer named, plus whatever else landed on the same stream.

    Capped at NOISE_LIMIT, because the reason is already here: the leftover lines are usually the
    merge echoing back the stack that `failure.stack` holds in full. The message and the view are
    the renderer's own text, so they go out through `_quoted` too: whatever they carry, the
    message stays one line.
    """
    drawing = f" while drawing {_quoted(failure.view)}" if failure.view is not None else ""
    frame = failure.frame()
    broke = f"; it broke at {frame}" if frame is not None else ""
    noise = _quoted(spoken.noise, NOISE_LIMIT)
    also = f"; it also printed: {noise}" if noise != NOTHING else ""
    return (
        f"the renderer refused {path}{drawing} ({failure.kind}): {_quoted(failure.message)}"
        f"{broke}{also}"
    )


def _what_went_wrong(path: Path, finished: subprocess.CompletedProcess[str], spoken: Spoken) -> str:
    """A renderer that exited non-zero and named no reason the engine could read.

    Both channels are quoted whole and uncapped. Either one can now be carrying everything, and
    when neither parsed, all there is to go on is all of it.
    """
    return (
        f"the renderer refused {path} and exited {_exited(finished.returncode)}; it said on "
        f"stderr: {_quoted(finished.stderr)} and on stdout: {_quoted(spoken.noise)}"
    )


def _said_nothing_readable(
    path: Path, finished: subprocess.CompletedProcess[str], spoken: Spoken
) -> str:
    """Exit zero, and no schema line: the renderer says it worked and never said what it drew."""
    return (
        f"the renderer finished {path} without printing a schema {JOB_SCHEMA} result on stdout, "
        f"so there is nothing to read; it said on stdout: {_quoted(spoken.noise)} and on stderr: "
        f"{_quoted(finished.stderr)}"
    )


def _exited(code: int) -> str:
    """The exit code, with the signal named when the process was killed by one.

    A negative code only ever meant killed, and "killed by SIGSEGV" is the difference between a
    diagnosable GL crash and a number.
    """
    if code >= 0:
        return str(code)
    try:
        return f"{code} ({signal.Signals(-code).name})"
    except ValueError:
        return str(code)
