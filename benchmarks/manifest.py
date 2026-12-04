"""Read a benchmark result's `manifest.json`, schema 1 or 2, into one shape.

The one place that knows the two schemas apart. Schema 1 is what the P4 runner wrote: the
operator's own Claude Code configuration was loaded, and its turn count and duration are the
harness's and are never read here. Its wall clock is derived from `started_at` and
`finished_at`, provisioning included. Schema 2 is what `benchmarks/run.py` writes from P5 on.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Final, Literal, cast

MANIFEST_NAME: Final = "manifest.json"
ENCODING: Final = "utf-8"
SCHEMAS: Final = frozenset({1, 2})

WallClockSource = Literal["session", "manifest-times"]


class ManifestUnreadable(Exception):
    """manifest.json is not JSON, has no integer schema, or a schema this reader does not know."""


@dataclass(frozen=True)
class Delivered:
    run: str
    lint_findings: int | None
    lint_clean: int | None
    raw_share: float | None
    carve_share: float | None
    lint: str | None
    """The delivered `lint.json`, relative to the result directory."""


@dataclass(frozen=True)
class Result:
    directory: Path
    schema: int
    set: str
    index: int
    id: str
    prompt: str
    status: str
    arm: str | None
    arm_sha256: str | None
    commit: str | None
    dirty: bool | None
    wheel_sha256: str | None
    model: str | None
    claude_version: str | None
    seal: str | None
    cost_usd: float | None
    wall_clock_seconds: float | None
    wall_clock_source: WallClockSource
    build_count: int | None
    delivered: Delivered | None


def read_result(directory: Path) -> Result | None:
    """The result in `directory`, or None when it holds no manifest."""
    path = directory / MANIFEST_NAME
    if not path.is_file():
        return None
    try:
        loaded: object = json.loads(path.read_text(encoding=ENCODING))
    except (OSError, ValueError) as failed:
        raise ManifestUnreadable(f"{path}: not JSON: {failed}") from failed
    if not isinstance(loaded, dict):
        raise ManifestUnreadable(f"{path}: not a JSON object")
    manifest = cast(dict[str, object], loaded)
    schema = _integer(manifest.get("schema"))
    if schema is None:
        raise ManifestUnreadable(f"{path}: no integer schema")
    if schema not in SCHEMAS:
        raise ManifestUnreadable(f"{path}: schema {schema} is not one of 1, 2")
    for key in ("set", "id", "prompt", "status"):
        if not isinstance(manifest.get(key), str):
            raise ManifestUnreadable(f"{path}: {key} is not a string")
    index = _integer(manifest.get("index"))
    if index is None:
        raise ManifestUnreadable(f"{path}: index is not an integer")
    baumeister = _section(manifest, "baumeister")
    harness = _section(manifest, "harness")
    session = _section(manifest, "session")
    delivered = _delivered(_section(manifest, "delivered"))
    if schema == 1:
        builds = manifest.get("builds")
        arm: Mapping[str, object] = {}
        seal: Mapping[str, object] = {}
        wall_clock = _elapsed(manifest.get("started_at"), manifest.get("finished_at"))
        source: WallClockSource = "manifest-times"
        build_count = len(cast(list[object], builds)) if isinstance(builds, list) else None
    else:
        arm = _section(manifest, "arm")
        seal = _section(manifest, "seal")
        wall_clock = _number(session.get("wall_clock_seconds"))
        source = "session"
        build_count = _integer(session.get("build_count"))
    return Result(
        directory=directory,
        schema=schema,
        set=cast(str, manifest["set"]),
        index=index,
        id=cast(str, manifest["id"]),
        prompt=cast(str, manifest["prompt"]),
        status=cast(str, manifest["status"]),
        arm=_string(arm.get("name")),
        arm_sha256=_string(arm.get("sha256")),
        commit=_string(baumeister.get("commit")),
        dirty=_boolean(baumeister.get("dirty")),
        wheel_sha256=_string(baumeister.get("wheel_sha256")),
        model=_string(harness.get("model")),
        claude_version=_string(harness.get("claude_version")),
        seal=_string(seal.get("name")),
        cost_usd=_number(session.get("cost_usd")),
        wall_clock_seconds=wall_clock,
        wall_clock_source=source,
        build_count=build_count,
        delivered=delivered,
    )


def read_set(set_dir: Path) -> tuple[Result, ...]:
    """Every result in the set, in prompt order."""
    if not set_dir.is_dir():
        return ()
    results = [
        result
        for path in sorted(set_dir.iterdir())
        if path.is_dir() and (result := read_result(path)) is not None
    ]
    return tuple(sorted(results, key=lambda result: result.index))


def _delivered(section: Mapping[str, object]) -> Delivered | None:
    run = _string(section.get("run"))
    if run is None:
        return None
    return Delivered(
        run=run,
        lint_findings=_integer(section.get("lint_findings")),
        lint_clean=_integer(section.get("lint_clean")),
        raw_share=_number(section.get("raw_share")),
        carve_share=_number(section.get("carve_share")),
        lint=_string(section.get("lint")),
    )


def _section(manifest: Mapping[str, object], key: str) -> Mapping[str, object]:
    value = manifest.get(key)
    return cast(dict[str, object], value) if isinstance(value, dict) else {}


def _elapsed(started: object, finished: object) -> float | None:
    if not isinstance(started, str) or not isinstance(finished, str):
        return None
    try:
        return (datetime.fromisoformat(finished) - datetime.fromisoformat(started)).total_seconds()
    except ValueError:
        return None


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _boolean(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None
