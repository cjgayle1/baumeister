"""A benchmark set as Studio reads it: the result manifests and the judge's line scores (D3).

A set is `<set>/<prompt-id>/manifest.json`, the result manifest, schema 1 (the P4 baseline) or
schema 2 (P5 on), with the delivered run copied to `<prompt-id>/run/`. The judge writes
`<set>/judge/<label>/<prompt-id>/judgement.json`. `benchmarks/manifest.py` reads the same files
for the compare report, but it is repository tooling and not in the wheel, so the product keeps
this second, smaller reader of the fields Studio shows. Optional fields are None when absent or
of the wrong type, as that reader does.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, cast

from baumeister.errors import BaumeisterError
from baumeister.studio.paths import confined_path

RESULT_MANIFEST_NAME: Final = "manifest.json"
RESULT_SCHEMAS: Final = frozenset({1, 2})
ARM_SCHEMA: Final = 2
RUN_DIR_NAME: Final = "run"
JUDGE_DIR_NAME: Final = "judge"
JUDGEMENT_NAME: Final = "judgement.json"
SCORE_KIND: Final = "score"
SCORED_STATUS: Final = "scored"

ENCODING: Final = "utf-8"


class ResultUnreadable(BaumeisterError):
    """A result manifest is not JSON, or not a schema Studio reads, or a required key is off."""


@dataclass(frozen=True)
class Problem:
    """Something Studio could not read, named by its file, which never stops a rebuild."""

    path: Path
    reason: str

    def line(self) -> str:
        return f"{self.path}: {self.reason}"


@dataclass(frozen=True)
class SetResult:
    directory: Path
    schema: int
    set: str
    index: int
    id: str
    prompt: str
    status: str
    arm: str | None
    started_at: str | None
    finished_at: str | None
    delivered_run: str | None

    @property
    def run_path(self) -> Path:
        return self.directory / RUN_DIR_NAME


@dataclass(frozen=True)
class LineScore:
    label: str
    position: int
    line: str
    score: int
    reason: str


def is_result(directory: Path) -> bool:
    """Whether `directory` holds a result manifest: a JSON object with string `set` and `id`.

    Never raises: a manifest.json that is anything else, readable or not, is not a result, and is
    left for the run manifest reader to judge.
    """
    path = confined_path(directory.absolute(), RESULT_MANIFEST_NAME)
    if path is None:
        return False
    try:
        if not path.is_file():
            return False
        loaded: object = json.loads(path.read_text(ENCODING))
    except (OSError, ValueError):
        return False
    if not isinstance(loaded, dict):
        return False
    manifest = cast(dict[str, object], loaded)
    return isinstance(manifest.get("set"), str) and isinstance(manifest.get("id"), str)


def read_result(directory: Path) -> SetResult | None:
    """The result in `directory`, or None when it holds no manifest or one that is not a result."""
    path = directory.absolute() / RESULT_MANIFEST_NAME
    try:
        if confined_path(path.parent, path.name, strict=True) is None or not path.is_file():
            return None
        raw = path.read_text(encoding=ENCODING)
    except FileNotFoundError:
        return None
    except OSError as error:
        raise ResultUnreadable(f"the result manifest {path} cannot be read ({error})") from error
    except UnicodeDecodeError as error:
        raise ResultUnreadable(f"the result manifest {path} is not UTF-8 text ({error})") from error
    try:
        loaded: object = json.loads(raw)
    except ValueError as error:
        raise ResultUnreadable(
            f"the result manifest {path} is not readable JSON ({error})"
        ) from error
    if not isinstance(loaded, dict):
        return None
    manifest = cast(dict[str, object], loaded)
    if not isinstance(manifest.get("set"), str) or not isinstance(manifest.get("id"), str):
        return None
    schema = _integer(manifest.get("schema"))
    if schema not in RESULT_SCHEMAS:
        raise ResultUnreadable(
            f"the result manifest {path} carries schema {manifest.get('schema')!r}, and Studio "
            f"reads schemas 1 and 2"
        )
    for key in ("prompt", "status"):
        if not isinstance(manifest.get(key), str):
            raise ResultUnreadable(_problem(path, key, manifest.get(key), "a string"))
    index = _integer(manifest.get("index"))
    if index is None:
        raise ResultUnreadable(_problem(path, "index", manifest.get("index"), "a whole number"))
    arm: Mapping[str, object] = _section(manifest, "arm") if schema == ARM_SCHEMA else {}
    return SetResult(
        directory=directory,
        schema=schema,
        set=cast(str, manifest["set"]),
        index=index,
        id=cast(str, manifest["id"]),
        prompt=cast(str, manifest["prompt"]),
        status=cast(str, manifest["status"]),
        arm=_string(arm.get("name")),
        started_at=_string(manifest.get("started_at")),
        finished_at=_string(manifest.get("finished_at")),
        delivered_run=_string(_section(manifest, "delivered").get("run")),
    )


def read_line_scores(
    set_dir: Path, result: SetResult
) -> tuple[tuple[LineScore, ...], tuple[Problem, ...]]:
    """Every judge label's line scores for one result, labels in name order and lines in the
    order the judgement stores them, with a problem for each judgement that could not be used.

    Only a scored judgement of the score kind is read. One whose `build.run` names a different
    run from the result's delivered one is a stale judgement and is skipped with a problem, so a
    score is never shown against the wrong build.
    """
    judge_dir = confined_path(set_dir.absolute(), JUDGE_DIR_NAME)
    if judge_dir is None or not judge_dir.is_dir():
        return (), ()
    scores: list[LineScore] = []
    problems: list[Problem] = []
    for label_dir in sorted(judge_dir.iterdir(), key=lambda path: path.name):
        path = confined_path(judge_dir, label_dir.name, result.id, JUDGEMENT_NAME)
        if path is None or not path.is_file():
            continue
        try:
            loaded: object = json.loads(path.read_text(encoding=ENCODING))
        except (OSError, ValueError) as error:
            problems.append(Problem(path, f"the judgement is not readable JSON ({error})"))
            continue
        if not isinstance(loaded, dict):
            problems.append(Problem(path, "the judgement is not a JSON object"))
            continue
        judgement = cast(dict[str, object], loaded)
        if judgement.get("kind") != SCORE_KIND or judgement.get("status") != SCORED_STATUS:
            continue
        judged = _string(_section(judgement, "build").get("run"))
        if (
            judged is not None
            and result.delivered_run is not None
            and judged != result.delivered_run
        ):
            problems.append(
                Problem(
                    path,
                    f"the judgement scores run {judged}, but the result delivered "
                    f"{result.delivered_run}; its scores are left out",
                )
            )
            continue
        lines = _lines(label_dir.name, judgement.get("scores"))
        if lines is None:
            problems.append(
                Problem(path, "the judgement's scores are not lines of a whole score and a reason")
            )
            continue
        scores.extend(lines)
    return tuple(scores), tuple(problems)


def _lines(label: str, value: object) -> tuple[LineScore, ...] | None:
    if not isinstance(value, dict):
        return None
    lines: list[LineScore] = []
    for position, (line, entry) in enumerate(cast(dict[str, object], value).items()):
        if not isinstance(entry, dict):
            return None
        fields = cast(dict[str, object], entry)
        score = _integer(fields.get("score"))
        reason = fields.get("reason")
        if score is None or not isinstance(reason, str):
            return None
        lines.append(LineScore(label, position, line, score, reason))
    return tuple(lines)


def _section(manifest: Mapping[str, object], key: str) -> Mapping[str, object]:
    value = manifest.get(key)
    return cast(dict[str, object], value) if isinstance(value, dict) else {}


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _problem(path: Path, key: str, found: object, wanted: str) -> str:
    missing = "nothing" if found is None else repr(found)
    return f"the result manifest {path} carries {key} {missing}, where {wanted} belongs"
