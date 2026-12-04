"""Reading what the renderer said, and making sure nothing of it is left running.

Everything here drives `run_job` through a shell command in place of `npm run render`, so it needs
neither Node, nor `renderer/node_modules`, nor the asset cache, and it is therefore unmarked and
lives in the fast lane. The buffers are measured ones: the stream shapes the Actions runner
produced when `xvfb-run` folded the renderer's stderr into its stdout.

`Spoken.of` and `RenderFailure.of` are pure parsers of that stream and are the one place a typo
becomes a silently swallowed reason, so they are tested on what they tolerate as much as on what
they read.
"""

import json
import os
import signal
import time
from pathlib import Path
from typing import Final

import pytest

from baumeister.drop import DROP
from baumeister.render import JOB_NAME, JOB_SCHEMA, FailureKind, RenderFailed, run_job
from baumeister.render.job import RenderFailure
from baumeister.render.runner import Spoken

SCRIPT: Final = "baumeister.render.runner.RENDER_SCRIPT"
TIMEOUT: Final = "baumeister.render.runner.TIMEOUT_SECONDS"
GRACE: Final = "baumeister.render.runner.KILL_GRACE_SECONDS"

REPLAYS: Final = ("sh", "-c", 'cat "$0"')
REPLAYS_AND_FAILS: Final = ("sh", "-c", 'cat "$0"; exit 1')
"""Print a canned buffer in place of running the renderer.

The runner passes the job path as `$0`, so the "job file" these are handed is the buffer.
"""

ORPHANS: Final = (
    "sh",
    "-c",
    'sh -c \'trap "" TERM; echo $$ > "$0"; sleep 120\' "$0" & wait',
)
"""A renderer that spawns a child of its own and hangs, the shape `npm` does.

The grandchild records its pid where the job path points and then ignores TERM, which is what
`xvfb-run` and a wedged GL stack amount to: the polite signal is not answered and only the group
kill ends it.
"""

ORPHAN_TIMEOUT: Final = 1
ORPHAN_GRACE: Final = 1
GONE_WITHIN_SECONDS: Final = 10
POLL_SECONDS: Final = 0.05

MERGED_MESSAGE: Final = (
    "no blockstates under /tmp/nowhere/26.2/assets/minecraft: fill the asset cache with "
    '"uv run baumeister assets fetch"'
)
MERGED_FRAMES: Final = (
    f"RenderError: {MERGED_MESSAGE}",
    "    at renderJob (file:///home/runner/work/baumeister/renderer/src/headless.ts:37:11)",
    "    at main (file:///home/runner/work/baumeister/renderer/src/headless.ts:155:38)",
    "    at file:///home/runner/work/baumeister/renderer/src/headless.ts:173:24",
    "    at ModuleJob.run (node:internal/modules/esm/module_job:274:25)",
)
MERGED_FAILURE: Final = "\n".join(
    (
        json.dumps(
            {
                "schema": JOB_SCHEMA,
                "ok": False,
                "error": {
                    "kind": "assets",
                    "message": MERGED_MESSAGE,
                    "stack": "\n".join(MERGED_FRAMES[:3]),
                },
            }
        ),
        *MERGED_FRAMES,
        "",
    )
)
"""stdout as the Actions runner produced it: the JSON answer on its own line, then the whole stack
after it, and nothing at all on stderr.

Assembled rather than pasted only so the JSON line fits this file's line length. Paths and line
numbers are illustrative; the shape, and which stream carries what, is the measurement.
"""


def good_result(name: str, file: Path) -> str:
    """One `ok: true` result on one line, the way the renderer writes it."""
    return json.dumps(
        {
            "schema": JOB_SCHEMA,
            "ok": True,
            "renderer": "0.1.0",
            "deepslate": "0.27.1",
            "drop": DROP,
            "atlas": {"ms": 91, "sprites": 34, "builds": 1},
            "unrendered": [],
            "untextured": [],
            "views": [
                {
                    "name": name,
                    "file": str(file),
                    "pixels": [693, 693],
                    "bytes": 143127,
                    "ms": 38,
                    "placeholders": 0,
                    "downscales": 0,
                }
            ],
            "ms": 401,
        }
    )


def buffer(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_stack_merged_into_stdout_still_names_the_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The measured condition: the answer is the first line and a stack follows it."""
    monkeypatch.setattr(SCRIPT, REPLAYS_AND_FAILS)

    with pytest.raises(RenderFailed) as failed:
        run_job(buffer(tmp_path, "merged.stdout", MERGED_FAILURE))

    assert failed.value.failure is not None
    assert failed.value.failure.kind is FailureKind.ASSETS
    assert "no blockstates" in str(failed.value)
    assert "\n" not in str(failed.value), "a BaumeisterError is one line on stderr"


def test_a_reason_that_carries_a_line_break_still_leaves_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The message and the view are the renderer's own text, so they may not be one line.

    BaumeisterError promises one line on stderr whatever the renderer said, so renderer-owned
    fields are flattened through the same quoter as the noise, not interpolated raw.
    """
    monkeypatch.setattr(SCRIPT, REPLAYS_AND_FAILS)
    payload = json.dumps(
        {
            "schema": JOB_SCHEMA,
            "ok": False,
            "error": {
                "kind": "view",
                "view": "iso_045",
                "message": "draw failed:\n  the atlas came back empty",
            },
        }
    )

    with pytest.raises(RenderFailed) as failed:
        run_job(buffer(tmp_path, "multiline.stdout", payload + "\n"))

    message = str(failed.value)
    assert "draw failed: | the atlas came back empty" in message
    assert "while drawing iso_045" in message
    assert "\n" not in message, "a BaumeisterError is one line on stderr"


def test_a_result_behind_merged_noise_is_still_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The half that would break a passing render: Xvfb before the answer, a merge after it."""
    monkeypatch.setattr(SCRIPT, REPLAYS)
    noisy = (
        "Xvfb: no protocol specified\n"
        f"{good_result('iso_045', tmp_path / 'iso_045.png')}\n"
        "libGL: something to say afterwards\n"
    )

    result = run_job(buffer(tmp_path, "noisy.stdout", noisy))

    assert [view.name for view in result.views] == ["iso_045"]


def test_a_stream_with_no_schema_line_quotes_both_channels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing parsed and exit zero: either channel may be carrying everything, so both go in."""
    monkeypatch.setattr(
        SCRIPT, ("sh", "-c", 'echo "Xvfb: no protocol specified"; echo "npm warned" >&2; exit 0')
    )

    with pytest.raises(RenderFailed) as failed:
        run_job(tmp_path / JOB_NAME)

    message = str(failed.value)
    assert "there is nothing to read" in message
    assert "Xvfb: no protocol specified" in message
    assert "npm warned" in message
    assert failed.value.failure is None


def test_the_answer_is_the_first_json_object_carrying_a_schema_key() -> None:
    spoken = Spoken.of(
        '{"not": "an answer"}\n'
        "not json at all\n"
        '{"schema": 2, "ok": true}\n'
        '{"schema": 2, "ok": false}\n'
    )

    assert spoken.answer == {"schema": 2, "ok": True}
    assert spoken.noise == '{"not": "an answer"}\nnot json at all\n{"schema": 2, "ok": false}'


def test_a_stream_with_nothing_readable_in_it_is_all_noise() -> None:
    spoken = Spoken.of("[1, 2, 3]\n{ not json\nplain text\n")

    assert spoken.answer is None
    assert spoken.noise == "[1, 2, 3]\n{ not json\nplain text"


@pytest.mark.parametrize(
    "payload",
    [
        None,
        "a string",
        [],
        {"schema": 2, "ok": True},
        {"schema": 2},
    ],
)
def test_only_ok_false_reads_as_a_failure(payload: object) -> None:
    assert RenderFailure.of(payload) is None


@pytest.mark.parametrize(
    "error",
    [
        None,
        "the renderer fell over",
        [],
        7,
    ],
)
def test_a_failure_whose_error_is_not_an_object_is_still_a_failure(error: object) -> None:
    """Tolerant where JobResult.of is strict: an unreadable reason must not become an exception,
    because the caller would then be told nothing at all about why the render stopped."""
    failure = RenderFailure.of({"schema": JOB_SCHEMA, "ok": False, "error": error})

    assert failure is not None
    assert failure.kind is FailureKind.RENDERER
    assert failure.message
    assert failure.view is None
    assert failure.frame() is None


@pytest.mark.parametrize("kind", ["", "nonsense", None, 3])
def test_a_kind_the_grammar_does_not_know_reads_as_renderer(kind: object) -> None:
    failure = RenderFailure.of(
        {"schema": JOB_SCHEMA, "ok": False, "error": {"kind": kind, "message": "it broke"}}
    )

    assert failure is not None
    assert failure.kind is FailureKind.RENDERER
    assert failure.message == "it broke"


def test_a_blank_view_or_stack_reads_as_absent_rather_than_empty() -> None:
    failure = RenderFailure.of(
        {
            "schema": JOB_SCHEMA,
            "ok": False,
            "error": {"kind": "view", "message": "it broke", "view": "   ", "stack": ""},
        }
    )

    assert failure is not None
    assert failure.view is None
    assert failure.stack is None
    assert failure.frame() is None


def test_the_frame_is_the_first_stack_line_that_names_a_site() -> None:
    failure = RenderFailure.of(
        {
            "schema": JOB_SCHEMA,
            "ok": False,
            "error": {"kind": "view", "message": "it broke", "stack": "\n".join(MERGED_FRAMES)},
        }
    )

    assert failure is not None
    assert failure.frame() == MERGED_FRAMES[1].strip()


def test_a_renderer_that_outlives_its_timeout_leaves_nothing_running(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The owed line: `subprocess.run` killed npm and left `xvfb-run` and `node` behind.

    The grandchild here ignores TERM, so only a group kill ends it, which is exactly the tree a
    wedged renderer leaves.
    """
    monkeypatch.setattr(SCRIPT, ORPHANS)
    monkeypatch.setattr(TIMEOUT, ORPHAN_TIMEOUT)
    monkeypatch.setattr(GRACE, ORPHAN_GRACE)
    recorded = tmp_path / "grandchild.pid"

    with pytest.raises(RenderFailed) as failed:
        run_job(recorded)

    assert "did not finish" in str(failed.value)
    assert "process group was killed" in str(failed.value)
    pid = int(recorded.read_text(encoding="utf-8").strip())
    assert _gone(pid), f"{pid} is still running, so the renderer left an orphan behind"


def _gone(pid: int) -> bool:
    deadline = time.monotonic() + GONE_WITHIN_SECONDS
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        time.sleep(POLL_SECONDS)
    os.kill(pid, signal.SIGKILL)
    return False
