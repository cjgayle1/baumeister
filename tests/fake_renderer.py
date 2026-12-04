"""A renderer that never starts Node, standing exactly where `npm run render` stands.

`tests/test_render_lane.py` already fakes the renderer at the process boundary by replacing
`RENDER_SCRIPT` with a shell command; this is the same double one level up. It reads a job file,
writes one stub PNG per view into the job's `out_dir`, and prints one schema 2 result line on
stdout, so everything above the subprocess is the real code: the default set, the job writer, the
retry, the sidecar, the iteration layout, the manifest row and the cleanup.

It reads no asset and draws nothing, so a `views.json` written in the fast lane says plainly that
the renderer was `fake` and Node never ran.

The contract it speaks is the one in `src/baumeister/render/job.py` and `renderer/src/job.ts`.
When they change, this changes.

Environment:

- `FAKE_RENDERER_COUNTER`: a file one line is appended to per invocation, so a test can count
  attempts and a crash can be armed for the first N of them.
- `FAKE_RENDERER_CRASH_VIEW`, with `FAKE_RENDERER_CRASH_KIND` (default `view`) and
  `FAKE_RENDERER_CRASH_TIMES` (default 1): on the first N attempts, print a schema 2 failure of
  that kind naming that view, with a stack, and exit 1.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Final, cast

SCHEMA: Final = 2
RENDERER: Final = "fake"
DEEPSLATE: Final = "0.0.0-fake"
ENCODING: Final = "utf-8"

PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
STUB_BYTES: Final = PNG_SIGNATURE + b"fake renderer stub\n"
PIXELS: Final = (64, 64)
VIEW_MS: Final = 3
ATLAS_MS: Final = 1
SPRITES: Final = 2

COUNTER_ENV: Final = "FAKE_RENDERER_COUNTER"
CRASH_VIEW_ENV: Final = "FAKE_RENDERER_CRASH_VIEW"
CRASH_KIND_ENV: Final = "FAKE_RENDERER_CRASH_KIND"
CRASH_TIMES_ENV: Final = "FAKE_RENDERER_CRASH_TIMES"
DEFAULT_KIND: Final = "view"
DEFAULT_TIMES: Final = 1

STACK: Final = (
    "RenderError: the fake renderer was told to crash\n"
    "    at renderView (file:///fake/renderer/src/headless.ts:99:13)\n"
    "    at renderJob (file:///fake/renderer/src/headless.ts:46:32)"
)


def attempt() -> int:
    """Which invocation this is, counting from one. Zero when nobody is counting."""
    counter = os.environ.get(COUNTER_ENV)
    if not counter:
        return 0
    path = Path(counter)
    with path.open("a", encoding=ENCODING) as record:
        record.write("attempt\n")
    return len(path.read_text(encoding=ENCODING).splitlines())


def crashing(this_attempt: int) -> str | None:
    """The view to crash on, or None when this attempt should draw."""
    view = os.environ.get(CRASH_VIEW_ENV)
    if not view:
        return None
    times = int(os.environ.get(CRASH_TIMES_ENV) or DEFAULT_TIMES)
    return view if this_attempt <= times else None


def refuse(view: str) -> int:
    kind = os.environ.get(CRASH_KIND_ENV) or DEFAULT_KIND
    failure = {
        "schema": SCHEMA,
        "ok": False,
        "error": {
            "kind": kind,
            "message": f"the fake renderer was told to crash on {view}",
            "view": view,
            "stack": STACK,
        },
    }
    sys.stdout.write(json.dumps(failure) + "\n")
    sys.stderr.write(STACK + "\n")
    return 1


def draw(job: dict[str, Any], out_dir: Path) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    views: list[dict[str, Any]] = []
    for view in cast(list[dict[str, Any]], job["views"]):
        name = cast(str, view["name"])
        file = out_dir / f"{name}.png"
        file.write_bytes(STUB_BYTES)
        views.append(
            {
                "name": name,
                "file": str(file),
                "pixels": [PIXELS[0], PIXELS[1]],
                "bytes": len(STUB_BYTES),
                "ms": VIEW_MS,
                "placeholders": 0,
                "downscales": 0,
            }
        )
    result = {
        "schema": SCHEMA,
        "ok": True,
        "renderer": RENDERER,
        "deepslate": DEEPSLATE,
        "drop": cast(str, job["drop"]),
        "atlas": {"ms": ATLAS_MS, "sprites": SPRITES, "builds": 1},
        "unrendered": [],
        "untextured": [],
        "views": views,
        "ms": ATLAS_MS + VIEW_MS * len(views),
    }
    sys.stdout.write(json.dumps(result) + "\n")
    return 0


def main(argv: list[str]) -> int:
    this_attempt = attempt()
    view = crashing(this_attempt)
    if view is not None:
        return refuse(view)
    job = cast(dict[str, Any], json.loads(Path(argv[0]).read_text(encoding=ENCODING)))
    return draw(job, Path(cast(str, job["out_dir"])))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
